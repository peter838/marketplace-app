"""
Load Testing Configuration for Marketplace API

Usage:
    locust -f locustfile.py --host=https://api.sourcesage.co

Or with custom parameters:
    locust -f locustfile.py --host=https://api.sourcesage.co -u 100 -r 10 --run-time 5m
"""
from locust import HttpUser, task, between, events
from locust.runners import MasterRunner
import random
import json


class MarketplaceUser(HttpUser):
    """Simulates a typical marketplace user browsing apps."""
    
    wait_time = between(1, 5)  # Wait 1-5 seconds between tasks
    
    def on_start(self):
        """Called when a user starts."""
        # Get CSRF token for state-changing operations
        response = self.client.get("/api/csrf-token")
        if response.status_code == 200:
            self.csrf_token = response.json().get("csrf_token")
        else:
            self.csrf_token = None
    
    @task(10)
    def list_apps(self):
        """Browse app listings - most common action."""
        # Test various query parameters
        params = {
            "page": random.randint(1, 5),
            "per_page": random.choice([12, 24, 48]),
            "sort": random.choice(["rating", "installs", "newest"])
        }
        
        # Occasionally add category filter
        if random.random() > 0.7:
            params["category"] = random.choice([
                "analytics", "integration", "automation", "reporting"
            ])
        
        # Occasionally add search
        if random.random() > 0.8:
            params["q"] = random.choice(["kumpulan", "invoice", "report", "sync"])
        
        with self.client.get(
            "/api/marketplace/apps",
            params=params,
            catch_response=True,
            name="/api/marketplace/apps"
        ) as response:
            if response.status_code == 200:
                data = response.json()
                if "items" in data:
                    response.success()
                else:
                    response.failure("Invalid response format")
            elif response.status_code == 429:
                response.success()  # Rate limiting is expected behavior
            else:
                response.failure(f"Unexpected status: {response.status_code}")
    
    @task(5)
    def view_app_detail(self):
        """View detailed app information."""
        app_slugs = ["kumpulan", "procure-analytics", "invoice-sync", "inventory-pro"]
        slug = random.choice(app_slugs)
        
        with self.client.get(
            f"/api/marketplace/apps/{slug}",
            catch_response=True,
            name="/api/marketplace/apps/[slug]"
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 404:
                response.success()  # 404 is valid for non-existent apps
            else:
                response.failure(f"Unexpected status: {response.status_code}")
    
    @task(3)
    def list_categories(self):
        """Browse categories."""
        self.client.get("/api/marketplace/categories", name="/api/marketplace/categories")
    
    @task(2)
    def search_apps(self):
        """Search for apps."""
        search_terms = ["analytics", "invoice", "report", "sync", "inventory", "kumpulan"]
        term = random.choice(search_terms)
        
        with self.client.get(
            "/api/marketplace/apps",
            params={"q": term, "page": 1, "per_page": 12},
            catch_response=True,
            name="/api/marketplace/apps (search)"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Search failed: {response.status_code}")


class AdminUser(HttpUser):
    """Simulates an admin user performing management tasks."""
    
    wait_time = between(3, 10)
    weight = 1  # Much fewer admin users
    
    def on_start(self):
        """Login as admin."""
        # In real scenario, would authenticate and get token
        self.admin_token = "test_admin_token"
        self.headers = {"Authorization": f"Bearer {self.admin_token}"}
    
    @task(5)
    def admin_list_apps(self):
        """Admin listing all apps."""
        self.client.get(
            "/api/admin/apps",
            headers=self.headers,
            name="/api/admin/apps"
        )
    
    @task(2)
    def admin_create_app(self):
        """Admin creating a new app."""
        app_data = {
            "name": f"Test App {random.randint(1000, 9999)}",
            "slug": f"test-app-{random.randint(1000, 9999)}",
            "description": "A test application created during load testing",
            "tagline": "Test tagline",
            "category": "analytics",
            "developer": "Test Developer",
            "website_url": "https://example.com",
            "is_published": False
        }
        
        with self.client.post(
            "/api/admin/apps",
            json=app_data,
            headers=self.headers,
            catch_response=True,
            name="/api/admin/apps (create)"
        ) as response:
            if response.status_code in [201, 200]:
                response.success()
            elif response.status_code == 401:
                response.success()  # Auth failure is expected without valid token
            else:
                response.failure(f"Create failed: {response.status_code}")
    
    @task(1)
    def admin_dashboard(self):
        """View admin dashboard stats."""
        self.client.get(
            "/api/admin/dashboard",
            headers=self.headers,
            name="/api/admin/dashboard"
        )


class HealthCheckUser(HttpUser):
    """Simulates health check probes."""
    
    wait_time = between(10, 30)  # Infrequent checks
    weight = 1
    
    @task
    def health_check(self):
        """Check API health."""
        with self.client.get(
            "/health",
            catch_response=True,
            name="/health"
        ) as response:
            if response.status_code == 200:
                try:
                    data = response.json()
                    if data.get("status") == "healthy":
                        response.success()
                    else:
                        response.failure(f"Unhealthy status: {data.get('status')}")
                except json.JSONDecodeError:
                    response.failure("Invalid JSON response")
            else:
                response.failure(f"Health check failed: {response.status_code}")
    
    @task
    def readiness_check(self):
        """Check API readiness."""
        self.client.get("/ready", name="/ready")


# Event hooks
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, response, context, exception, **kwargs):
    """Log slow requests."""
    if response_time > 1000:  # Log requests over 1 second
        print(f"SLOW REQUEST: {name} took {response_time}ms")


@events.quitting.add_listener
def on_quitting(environment, **kwargs):
    """Print summary when test ends."""
    if isinstance(environment.runner, MasterRunner):
        print("\n" + "="*50)
        print("LOAD TEST SUMMARY")
        print("="*50)
        stats = environment.runner.stats
        print(f"Total requests: {stats.total.num_requests}")
        print(f"Failed requests: {stats.total.num_failures}")
        print(f"Average response time: {stats.total.avg_response_time:.2f}ms")
        print(f"95th percentile: {stats.total.get_response_time_percentile(0.95):.2f}ms")
        print(f"99th percentile: {stats.total.get_response_time_percentile(0.99):.2f}ms")
        print("="*50)
