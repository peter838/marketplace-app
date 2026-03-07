#!/usr/bin/env python3
"""
API Client Generator

Generates TypeScript API client from FastAPI OpenAPI schema.
Supports multiple client styles: fetch, axios, react-query.
"""
import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Set

# Configuration
OUTPUT_DIR = Path(__file__).parent.parent.parent / "frontend" / "src" / "generated"
OPENAPI_PATH = Path(__file__).parent.parent / "app" / "core" / "openapi.py"


@dataclass
class Endpoint:
    """Represents an API endpoint."""
    method: str
    path: str
    operation_id: str
    summary: str
    description: str
    parameters: List[Dict]
    request_body: Optional[Dict]
    responses: Dict
    tags: List[str]
    security: Optional[List[Dict]]


@dataclass
class Schema:
    """Represents a data schema."""
    name: str
    properties: Dict
    required: List[str]
    description: str


class TypeScriptGenerator:
    """Generates TypeScript code from OpenAPI schema."""
    
    # Type mapping from OpenAPI to TypeScript
    TYPE_MAP = {
        "string": "string",
        "integer": "number",
        "number": "number",
        "boolean": "boolean",
        "array": "Array",
        "object": "Record<string, any>",
    }
    
    def __init__(self, openapi_schema: Dict):
        self.schema = openapi_schema
        self.endpoints: List[Endpoint] = []
        self.schemas: Dict[str, Schema] = {}
        self._parse_schema()
    
    def _parse_schema(self) -> None:
        """Parse OpenAPI schema into structured data."""
        # Parse paths
        for path, methods in self.schema.get("paths", {}).items():
            for method, spec in methods.items():
                if method == "parameters":
                    continue
                
                endpoint = Endpoint(
                    method=method.upper(),
                    path=path,
                    operation_id=spec.get("operationId", self._generate_operation_id(method, path)),
                    summary=spec.get("summary", ""),
                    description=spec.get("description", ""),
                    parameters=spec.get("parameters", []),
                    request_body=spec.get("requestBody"),
                    responses=spec.get("responses", {}),
                    tags=spec.get("tags", []),
                    security=spec.get("security")
                )
                self.endpoints.append(endpoint)
        
        # Parse schemas
        for name, spec in self.schema.get("components", {}).get("schemas", {}).items():
            self.schemas[name] = Schema(
                name=name,
                properties=spec.get("properties", {}),
                required=spec.get("required", []),
                description=spec.get("description", "")
            )
    
    def _generate_operation_id(self, method: str, path: str) -> str:
        """Generate operation ID from method and path."""
        # Convert /api/v1/marketplace/apps/{id} to getMarketplaceAppsById
        parts = path.replace("/api/v1", "").replace("/", " ").replace("{", "").replace("}", "").split()
        words = [method.lower()] + [p.title() for p in parts if p]
        return "".join(words)
    
    def _openapi_type_to_ts(self, prop: Dict, name: str = "") -> str:
        """Convert OpenAPI type to TypeScript type."""
        if "$ref" in prop:
            ref = prop["$ref"].split("/")[-1]
            return ref
        
        schema_type = prop.get("type", "any")
        
        if schema_type == "array":
            items = prop.get("items", {})
            item_type = self._openapi_type_to_ts(items)
            return f"Array<{item_type}>"
        
        if schema_type == "object":
            if "additionalProperties" in prop:
                value_type = self._openapi_type_to_ts(prop["additionalProperties"])
                return f"Record<string, {value_type}>"
            return "Record<string, any>"
        
        # Handle enum
        if "enum" in prop:
            return " | ".join(f'"{e}"' for e in prop["enum"])
        
        # Handle format
        fmt = prop.get("format", "")
        if fmt == "date-time":
            return "string"  # Could be Date
        if fmt == "date":
            return "string"
        if fmt == "uuid":
            return "string"
        
        return self.TYPE_MAP.get(schema_type, "any")
    
    def _generate_types(self) -> str:
        """Generate TypeScript interfaces from schemas."""
        lines = ["// Auto-generated types from OpenAPI schema", ""]
        
        for name, schema in self.schemas.items():
            if schema.description:
                lines.append(f"/** {schema.description} */")
            
            lines.append(f"export interface {name} {{")
            
            for prop_name, prop_spec in schema.properties.items():
                optional = prop_name not in schema.required
                ts_type = self._openapi_type_to_ts(prop_spec, prop_name)
                
                if prop_spec.get("description"):
                    lines.append(f"  /** {prop_spec['description']} */")
                
                lines.append(f"  {prop_name}{'?' if optional else ''}: {ts_type};")
            
            lines.append("}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _generate_endpoint_types(self) -> str:
        """Generate types for endpoint parameters and responses."""
        lines = ["// Endpoint parameter and response types", ""]
        
        for endpoint in self.endpoints:
            # Request parameters type
            if endpoint.parameters:
                lines.append(f"export interface {endpoint.operation_id}Params {{")
                for param in endpoint.parameters:
                    param_name = param["name"]
                    param_schema = param.get("schema", {})
                    ts_type = self._openapi_type_to_ts(param_schema)
                    optional = param.get("required", False) is False
                    lines.append(f"  {param_name}{'?' if optional else ''}: {ts_type};")
                lines.append("}")
                lines.append("")
            
            # Request body type
            if endpoint.request_body:
                content = endpoint.request_body.get("content", {})
                if "application/json" in content:
                    schema = content["application/json"].get("schema", {})
                    if "$ref" in schema:
                        # Reference existing type
                        pass
                    else:
                        lines.append(f"export interface {endpoint.operation_id}Body {{")
                        for prop_name, prop_spec in schema.get("properties", {}).items():
                            ts_type = self._openapi_type_to_ts(prop_spec)
                            optional = prop_name not in schema.get("required", [])
                            lines.append(f"  {prop_name}{'?' if optional else ''}: {ts_type};")
                        lines.append("}")
                        lines.append("")
            
            # Response type
            success_response = endpoint.responses.get("200") or endpoint.responses.get("201")
            if success_response:
                content = success_response.get("content", {})
                if "application/json" in content:
                    schema = content["application/json"].get("schema", {})
                    if "$ref" not in schema:
                        lines.append(f"export interface {endpoint.operation_id}Response {{")
                        for prop_name, prop_spec in schema.get("properties", {}).items():
                            ts_type = self._openapi_type_to_ts(prop_spec)
                            optional = prop_name not in schema.get("required", [])
                            lines.append(f"  {prop_name}{'?' if optional else ''}: {ts_type};")
                        lines.append("}")
                        lines.append("")
        
        return "\n".join(lines)
    
    def _generate_fetch_client(self) -> str:
        """Generate fetch-based API client."""
        lines = [
            "// Auto-generated API client (fetch-based)",
            "",
            "import type * as types from './types';",
            "",
            "const API_BASE_URL = import.meta.env.VITE_API_URL || '/api';",
            "",
            "interface RequestConfig {",
            "  headers?: Record<string, string>;",
            "  signal?: AbortSignal;",
            "}",
            "",
            "class ApiError extends Error {",
            "  constructor(",
            "    message: string,",
            "    public status: number,",
            "    public data?: unknown",
            "  ) {",
            "    super(message);",
            "    this.name = 'ApiError';",
            "  }",
            "}",
            "",
            "async function request<T>(",
            "  method: string,",
            "  path: string,",
            "  body?: unknown,",
            "  config: RequestConfig = {}",
            "): Promise<T> {",
            "  const url = `${API_BASE_URL}${path}`;",
            "  const headers: Record<string, string> = {",
            "    'Content-Type': 'application/json',",
            "    ...config.headers,",
            "  };",
            "",
            "  const token = localStorage.getItem('token');",
            "  if (token) {",
            "    headers['Authorization'] = `Bearer ${token}`;",
            "  }",
            "",
            "  const response = await fetch(url, {",
            "    method,",
            "    headers,",
            "    body: body ? JSON.stringify(body) : undefined,",
            "    signal: config.signal,",
            "  });",
            "",
            "  if (!response.ok) {",
            "    const error = await response.json().catch(() => ({ error: 'Unknown error' }));",
            "    throw new ApiError(",
            "      error.error || error.message || `HTTP ${response.status}`,",
            "      response.status,",
            "      error",
            "    );",
            "  }",
            "",
            "  if (response.status === 204) {",
            "    return undefined as T;",
            "  }",
            "",
            "  return response.json();",
            "}",
            "",
        ]
        
        # Group endpoints by tag
        endpoints_by_tag: Dict[str, List[Endpoint]] = {}
        for endpoint in self.endpoints:
            tag = endpoint.tags[0] if endpoint.tags else "Default"
            if tag not in endpoints_by_tag:
                endpoints_by_tag[tag] = []
            endpoints_by_tag[tag].append(endpoint)
        
        # Generate methods for each tag
        for tag, endpoints in endpoints_by_tag.items():
            class_name = f"{tag}Api"
            lines.append(f"export class {class_name} {{")
            
            for endpoint in endpoints:
                # Generate method signature
                params_type = f"types.{endpoint.operation_id}Params" if endpoint.parameters else "void"
                body_type = ""
                if endpoint.request_body:
                    body_type = f", body: types.{endpoint.operation_id}Body"
                
                response_type = "unknown"
                success_response = endpoint.responses.get("200") or endpoint.responses.get("201")
                if success_response:
                    content = success_response.get("content", {})
                    if "application/json" in content:
                        schema = content["application/json"].get("schema", {})
                        if "$ref" in schema:
                            response_type = f"types.{schema['$ref'].split('/')[-1]}"
                        else:
                            response_type = f"types.{endpoint.operation_id}Response"
                
                # Build path with parameters
                path_template = endpoint.path.replace("/api/v1", "")
                param_names = re.findall(r"\{(\w+)\}", path_template)
                
                method_params = []
                if endpoint.parameters:
                    method_params.append("params: " + params_type)
                if endpoint.request_body:
                    method_params.append("body: unknown")
                method_params.append("config?: RequestConfig")
                
                lines.append(f"  /** {endpoint.summary} */")
                lines.append(f"  async {endpoint.operation_id}(")
                lines.append(f"    {', '.join(method_params)}")
                lines.append(f"  ): Promise<{response_type}> {{")
                
                # Build path
                path = path_template
                for param_name in param_names:
                    path = path.replace(f"{{{param_name}}}", f"${{params.{param_name}}}")
                
                # Add query parameters
                query_params = [p for p in endpoint.parameters if p.get("in") == "query"]
                if query_params:
                    lines.append(f"    const query = new URLSearchParams();")
                    for param in query_params:
                        param_name = param["name"]
                        lines.append(f"    if (params?.{param_name}) query.set('{param_name}', String(params.{param_name}));")
                    path = f"`${{path}}?${{query}}`"
                
                body_arg = "body" if endpoint.request_body else "undefined"
                lines.append(f"    return request('{endpoint.method}', `{path}`, {body_arg}, config);")
                lines.append(f"  }}")
                lines.append("")
            
            lines.append("}")
            lines.append("")
        
        # Export singleton instances
        for tag in endpoints_by_tag.keys():
            var_name = f"{tag.lower()}Api"
            class_name = f"{tag}Api"
            lines.append(f"export const {var_name} = new {class_name}();")
        
        lines.append("")
        lines.append("export { ApiError };")
        
        return "\n".join(lines)
    
    def _generate_react_query_hooks(self) -> str:
        """Generate React Query hooks."""
        lines = [
            "// Auto-generated React Query hooks",
            "",
            "import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';",
            "import * as api from './api';",
            "import type * as types from './types';",
            "",
            "// Query keys",
            "export const queryKeys = {",
        ]
        
        # Generate query keys
        for endpoint in self.endpoints:
            if endpoint.method == "GET":
                key_name = endpoint.operation_id.replace("get", "").replace("list", "")
                key_name = key_name[0].lower() + key_name[1:] if key_name else "data"
                lines.append(f"  {key_name}: ['{key_name}'] as const,")
        
        lines.append("};")
        lines.append("")
        
        # Generate hooks
        for endpoint in self.endpoints:
            if endpoint.method == "GET":
                # Generate useQuery hook
                hook_name = f"use{endpoint.operation_id[0].upper()}{endpoint.operation_id[1:]}"
                params_type = f"types.{endpoint.operation_id}Params" if endpoint.parameters else "void"
                
                lines.append(f"export function {hook_name}(")
                if endpoint.parameters:
                    lines.append(f"  params: {params_type},")
                lines.append(f"  options?: Parameters<typeof useQuery>[2]")
                lines.append(f") {{")
                
                key_name = endpoint.operation_id.replace("get", "").replace("list", "")
                key_name = key_name[0].lower() + key_name[1:] if key_name else "data"
                
                if endpoint.parameters:
                    lines.append(f"  return useQuery({{")
                    lines.append(f"    queryKey: [...queryKeys.{key_name}, params],")
                    lines.append(f"    queryFn: () => api.{endpoint.tags[0].lower() if endpoint.tags else 'default'}Api.{endpoint.operation_id}(params),")
                    lines.append(f"    ...options,")
                    lines.append(f"  }});")
                else:
                    lines.append(f"  return useQuery({{")
                    lines.append(f"    queryKey: queryKeys.{key_name},")
                    lines.append(f"    queryFn: () => api.{endpoint.tags[0].lower() if endpoint.tags else 'default'}Api.{endpoint.operation_id}(),")
                    lines.append(f"    ...options,")
                    lines.append(f"  }});")
                
                lines.append(f"}}")
                lines.append("")
            
            elif endpoint.method in ["POST", "PUT", "PATCH", "DELETE"]:
                # Generate useMutation hook
                hook_name = f"use{endpoint.operation_id[0].upper()}{endpoint.operation_id[1:]}"
                
                lines.append(f"export function {hook_name}() {{")
                lines.append(f"  const queryClient = useQueryClient();")
                lines.append(f"  return useMutation({{")
                lines.append(f"    mutationFn: api.{endpoint.tags[0].lower() if endpoint.tags else 'default'}Api.{endpoint.operation_id},")
                lines.append(f"    onSuccess: () => {{")
                lines.append(f"      // Invalidate relevant queries")
                lines.append(f"      queryClient.invalidateQueries();")
                lines.append(f"    }},")
                lines.append(f"  }});")
                lines.append(f"}}")
                lines.append("")
        
        return "\n".join(lines)
    
    def generate(self) -> Dict[str, str]:
        """Generate all client files."""
        return {
            "types.ts": self._generate_types() + self._generate_endpoint_types(),
            "api.ts": self._generate_fetch_client(),
            "hooks.ts": self._generate_react_query_hooks(),
        }


def load_openapi_schema() -> Dict:
    """Load OpenAPI schema from the application."""
    # In a real implementation, this would:
    # 1. Import the FastAPI app
    # 2. Generate the OpenAPI schema
    # 3. Return it as a dict
    
    # For now, return a minimal schema
    return {
        "openapi": "3.0.0",
        "info": {"title": "Marketplace API", "version": "1.0.0"},
        "paths": {},
        "components": {"schemas": {}}
    }


def main():
    """Main entry point."""
    print("🔧 Generating API client...")
    
    # Load OpenAPI schema
    schema = load_openapi_schema()
    
    # Generate client
    generator = TypeScriptGenerator(schema)
    files = generator.generate()
    
    # Create output directory
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    # Write files
    for filename, content in files.items():
        filepath = OUTPUT_DIR / filename
        filepath.write_text(content)
        print(f"  ✓ Generated {filename}")
    
    print(f"\n✅ API client generated in {OUTPUT_DIR}")
    print("\nNext steps:")
    print("  1. Install React Query: npm install @tanstack/react-query")
    print("  2. Import types: import type { App } from './generated/types'")
    print("  3. Use API client: import { marketplaceApi } from './generated/api'")
    print("  4. Or use hooks: import { useListApps } from './generated/hooks'")


if __name__ == "__main__":
    main()
