"""
Database Seeding for Development and Testing

Provides realistic test data for development, testing, and demos.
"""
import uuid
import random
from datetime import datetime, timedelta
from typing import List, Dict, Any, Optional
import asyncio


class DataSeeder:
    """Seeds database with test data."""
    
    # Sample data for generation
    CATEGORIES = [
        {"slug": "sourcing-procurement", "name": "Sourcing & Procurement", "description": "Tools for finding suppliers and managing RFQs"},
        {"slug": "product-management", "name": "Product Management", "description": "PIM and catalog management tools"},
        {"slug": "pricing-margins", "name": "Pricing & Margins", "description": "Dynamic pricing and cost analysis"},
        {"slug": "logistics-fulfillment", "name": "Logistics & Fulfillment", "description": "Shipping and warehousing solutions"},
        {"slug": "payments-finance", "name": "Payments & Finance", "description": "Payment processing and financial reporting"},
        {"slug": "analytics-reporting", "name": "Analytics & Reporting", "description": "Sales analytics and dashboards"},
        {"slug": "communication", "name": "Communication", "description": "Supplier messaging and collaboration"},
        {"slug": "compliance-security", "name": "Compliance & Security", "description": "Tax and regulatory compliance tools"},
        {"slug": "productivity-workflow", "name": "Productivity & Workflow", "description": "Automation and productivity tools"},
        {"slug": "integration-connectivity", "name": "Integration & Connectivity", "description": "ERP and CRM integrations"},
    ]
    
    APP_PREFIXES = ["Smart", "Pro", "Auto", "Cloud", "Sync", "Flow", "Link", "Hub", "Base", "Core"]
    APP_SUFFIXES = ["Manager", "Sync", "Connect", "Flow", "Hub", "Pro", "Plus", "360", "AI", "IQ"]
    APP_DOMAINS = ["inventory", "orders", "products", "suppliers", "analytics", "shipping", "payments", "compliance"]
    
    DEVELOPER_NAMES = [
        "TechFlow Solutions", "DataSync Inc", "CloudBridge Labs", "AutoM8 Systems",
        "SmartLink Technologies", "ProCore Software", "NextGen Integrations",
        "DigitalFlow Systems", "SyncWise Technologies", "CloudHub Solutions"
    ]
    
    FEATURES = [
        "Real-time synchronization",
        "Automated workflows",
        "Advanced analytics dashboard",
        "Multi-channel support",
        "AI-powered insights",
        "Customizable reports",
        "API access",
        "Webhook notifications",
        "Bulk operations",
        "Role-based access control",
        "Audit logging",
        "Data export",
        "Custom integrations",
        "Mobile app support",
        "24/7 monitoring"
    ]
    
    PRICING_TYPES = ["free", "freemium", "paid"]
    APP_STATUSES = ["pending", "approved", "rejected", "suspended"]
    
    def __init__(self, db_client=None):
        self.db = db_client
        self.generated_ids = {
            "categories": [],
            "apps": [],
            "developers": [],
        }
    
    def generate_slug(self, name: str) -> str:
        """Generate URL-friendly slug."""
        return name.lower().replace(" ", "-").replace("&", "and")[:50]
    
    def generate_app_name(self) -> str:
        """Generate a realistic app name."""
        prefix = random.choice(self.APP_PREFIXES)
        suffix = random.choice(self.APP_SUFFIXES)
        domain = random.choice(self.APP_DOMAINS)
        return f"{prefix}{domain.capitalize()}{suffix}"
    
    def generate_description(self, app_name: str) -> str:
        """Generate app description."""
        templates = [
            f"{app_name} helps you streamline your {random.choice(self.APP_DOMAINS)} operations with powerful automation and real-time insights.",
            f"Transform your {random.choice(self.APP_DOMAINS)} workflow with {app_name}. Built for modern businesses.",
            f"The most trusted {random.choice(self.APP_DOMAINS)} solution. {app_name} powers thousands of businesses worldwide.",
            f"{app_name}: Enterprise-grade {random.choice(self.APP_DOMAINS)} management made simple.",
        ]
        return random.choice(templates)
    
    def generate_features(self, count: int = 5) -> List[str]:
        """Generate random feature list."""
        return random.sample(self.FEATURES, min(count, len(self.FEATURES)))
    
    def generate_category_data(self) -> List[Dict[str, Any]]:
        """Generate category seed data."""
        categories = []
        for i, cat in enumerate(self.CATEGORIES):
            categories.append({
                "id": str(uuid.uuid4()),
                "slug": cat["slug"],
                "name": cat["name"],
                "description": cat["description"],
                "display_order": i,
                "is_active": True,
                "created_at": datetime.utcnow().isoformat(),
            })
        return categories
    
    def generate_developer_data(self, count: int = 10) -> List[Dict[str, Any]]:
        """Generate developer seed data."""
        developers = []
        for i in range(min(count, len(self.DEVELOPER_NAMES))):
            developers.append({
                "id": str(uuid.uuid4()),
                "name": self.DEVELOPER_NAMES[i],
                "email": f"contact@{self.generate_slug(self.DEVELOPER_NAMES[i])}.com",
                "website": f"https://{self.generate_slug(self.DEVELOPER_NAMES[i])}.com",
                "verified": random.choice([True, True, True, False]),  # 75% verified
                "created_at": datetime.utcnow().isoformat(),
            })
        return developers
    
    def generate_app_data(
        self,
        categories: List[Dict[str, Any]],
        developers: List[Dict[str, Any]],
        count: int = 50
    ) -> List[Dict[str, Any]]:
        """Generate app seed data."""
        apps = []
        
        for i in range(count):
            app_name = self.generate_app_name()
            developer = random.choice(developers)
            category = random.choice(categories)
            status = random.choices(
                self.APP_STATUSES,
                weights=[10, 80, 5, 5]  # Mostly approved apps
            )[0]
            
            created_at = datetime.utcnow() - timedelta(days=random.randint(1, 365))
            
            app = {
                "id": str(uuid.uuid4()),
                "name": app_name,
                "slug": self.generate_slug(app_name),
                "description": self.generate_description(app_name),
                "short_description": f"Streamline your {random.choice(self.APP_DOMAINS)} with {app_name}",
                "developer_id": developer["id"],
                "primary_category_id": category["id"],
                "logo_url": f"https://placehold.co/200x200/3B82F6/FFFFFF?text={app_name[:2]}",
                "website_url": f"https://example.com/{self.generate_slug(app_name)}",
                "status": status,
                "key_features": self.generate_features(random.randint(3, 8)),
                "screenshots": [
                    f"https://placehold.co/800x600/E5E7EB/374151?text=Screenshot+{j+1}"
                    for j in range(random.randint(2, 5))
                ],
                "pricing_type": random.choice(self.PRICING_TYPES),
                "pricing_details": self._generate_pricing_details(),
                "support_email": f"support@{self.generate_slug(developer['name'])}.com",
                "average_rating": round(random.uniform(3.0, 5.0), 1) if status == "approved" else 0,
                "review_count": random.randint(0, 500) if status == "approved" else 0,
                "install_count": random.randint(0, 10000) if status == "approved" else 0,
                "created_at": created_at.isoformat(),
                "updated_at": (created_at + timedelta(days=random.randint(0, 30))).isoformat(),
            }
            apps.append(app)
        
        return apps
    
    def _generate_pricing_details(self) -> Dict[str, Any]:
        """Generate pricing details."""
        pricing_type = random.choice(self.PRICING_TYPES)
        
        if pricing_type == "free":
            return {
                "type": "free",
                "description": "Free forever",
                "features": ["Basic features", "Community support"]
            }
        elif pricing_type == "freemium":
            return {
                "type": "freemium",
                "free_tier": {
                    "description": "Free for up to 100 products",
                    "features": ["Basic sync", "Email support"]
                },
                "paid_tier": {
                    "price": random.choice([9.99, 19.99, 29.99, 49.99]),
                    "billing": "monthly",
                    "features": ["Unlimited products", "Priority support", "Advanced analytics"]
                }
            }
        else:  # paid
            return {
                "type": "paid",
                "plans": [
                    {
                        "name": "Starter",
                        "price": random.choice([19.99, 29.99, 39.99]),
                        "billing": "monthly",
                        "features": ["Up to 1,000 products", "Basic support"]
                    },
                    {
                        "name": "Professional",
                        "price": random.choice([49.99, 79.99, 99.99]),
                        "billing": "monthly",
                        "features": ["Unlimited products", "Priority support", "API access"]
                    }
                ]
            }
    
    def generate_app_category_mappings(
        self,
        apps: List[Dict[str, Any]],
        categories: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Generate app-category mappings."""
        mappings = []
        
        for app in apps:
            # Primary category
            mappings.append({
                "app_id": app["id"],
                "category_id": app["primary_category_id"],
                "is_primary": True
            })
            
            # Secondary categories (0-2)
            secondary_cats = random.sample(
                [c for c in categories if c["id"] != app["primary_category_id"]],
                min(random.randint(0, 2), len(categories) - 1)
            )
            for cat in secondary_cats:
                mappings.append({
                    "app_id": app["id"],
                    "category_id": cat["id"],
                    "is_primary": False
                })
        
        return mappings
    
    def generate_reviews(
        self,
        apps: List[Dict[str, Any]],
        count_per_app: int = 10
    ) -> List[Dict[str, Any]]:
        """Generate app reviews."""
        reviews = []
        review_templates = [
            "Great app! Saved us hours of manual work.",
            "Easy to set up and works perfectly with our workflow.",
            "Good features but documentation could be better.",
            "Excellent customer support. Highly recommended!",
            "Does exactly what it says. Very reliable.",
            "A bit pricey but worth it for the time saved.",
            "Love the automation features. Game changer!",
            "Had some issues initially but support helped resolve them.",
            "Perfect for our needs. Would recommend to others.",
            "Solid app with regular updates and improvements.",
        ]
        
        for app in apps:
            if app["status"] != "approved":
                continue
            
            num_reviews = min(random.randint(1, count_per_app), app.get("review_count", 0))
            
            for _ in range(num_reviews):
                rating = random.choices(
                    [1, 2, 3, 4, 5],
                    weights=[2, 3, 10, 30, 55]  # Skewed towards positive
                )[0]
                
                reviews.append({
                    "id": str(uuid.uuid4()),
                    "app_id": app["id"],
                    "user_id": str(uuid.uuid4()),
                    "rating": rating,
                    "review": random.choice(review_templates) if rating >= 4 else "Needs improvement.",
                    "helpful_count": random.randint(0, 50),
                    "verified": random.choice([True, False]),
                    "created_at": (datetime.utcnow() - timedelta(days=random.randint(1, 180))).isoformat(),
                })
        
        return reviews
    
    async def seed_all(self, clear_existing: bool = False) -> Dict[str, List[Dict[str, Any]]]:
        """Generate all seed data."""
        categories = self.generate_category_data()
        developers = self.generate_developer_data()
        apps = self.generate_app_data(categories, developers, count=50)
        mappings = self.generate_app_category_mappings(apps, categories)
        reviews = self.generate_reviews(apps)
        
        return {
            "categories": categories,
            "developers": developers,
            "apps": apps,
            "app_category_mappings": mappings,
            "reviews": reviews,
        }
    
    def get_seed_sql(self, data: Dict[str, List[Dict[str, Any]]]) -> str:
        """Generate SQL INSERT statements from seed data."""
        sql = []
        
        # Categories
        for cat in data["categories"]:
            sql.append(f"""
                INSERT INTO app_categories (id, slug, name, description, display_order, is_active, created_at)
                VALUES ('{cat['id']}', '{cat['slug']}', '{cat['name']}', '{cat['description']}', 
                        {cat['display_order']}, {cat['is_active']}, '{cat['created_at']}');
            """)
        
        # Apps (simplified - would need proper JSON escaping in production)
        for app in data["apps"]:
            sql.append(f"""
                INSERT INTO apps (id, name, slug, description, developer_id, primary_category_id, 
                                  status, average_rating, review_count, install_count, created_at, updated_at)
                VALUES ('{app['id']}', '{app['name']}', '{app['slug']}', '{app['description'][:100]}...',
                        '{app['developer_id']}', '{app['primary_category_id']}', '{app['status']}',
                        {app['average_rating']}, {app['review_count']}, {app['install_count']},
                        '{app['created_at']}', '{app['updated_at']}');
            """)
        
        return "\n".join(sql)


# Global seeder instance
seeder = DataSeeder()
