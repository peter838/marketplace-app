"""
Load Testing Scenarios with Locust

Comprehensive load tests for the marketplace API.
Run with: locust -f locustfile.py --host=http://localhost:8000
"""
import random
import json
from locust import HttpUser, task, between, events
from locust.runners import MasterRunner


class MarketplaceUser(HttpUser):
    """Simulated marketplace user."""
    
    wait_time = between(1, 5)
    
    def on_start(self):
        """Setup when user starts."""
        self.api_key = "test-api-key"
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        self.app_ids = []
    
    @task(10)
    def browse_apps(self):
        """Browse marketplace apps - most common operation."""
        # List apps with various filters
        params = {
            "page": random.randint(1, 5),
            "limit": random.choice([10, 20, 50]),
        }
        
        # Occasionally add filters
        if random.random() > 0.7:
            params["category"] = random.choice([
                "productivity", "utilities", "development", "design"
            ])
        
        if random.random() > 0.8:
            params["sort"] = random.choice(["name", "rating", "downloads"])
        
        with self.client.get(
            "/api/v1/marketplace/apps",
            params=params,
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/apps (browse)"
        ) as response:
            if response.status_code == 200:
                data = response.json()
                # Store app IDs for later use
                if "data" in data and isinstance(data["data"], list):
                    self.app_ids = [app.get("id") for app in data["data"][:10]]
                response.success()
            else:
                response.failure(f"Failed to browse apps: {response.status_code}")
    
    @task(5)
    def search_apps(self):
        """Search for apps."""
        search_terms = [
            "editor", "cloud", "storage", "analytics", "chat", "email",
            "calendar", "database", "security", "monitoring", "test"
        ]
        
        query = random.choice(search_terms)
        
        with self.client.get(
            f"/api/v1/marketplace/apps/search?q={query}",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/apps/search"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Search failed: {response.status_code}")
    
    @task(5)
    def view_app_details(self):
        """View detailed app information."""
        if not self.app_ids:
            return
        
        app_id = random.choice(self.app_ids)
        
        with self.client.get(
            f"/api/v1/marketplace/apps/{app_id}",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/apps/{id}"
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 404:
                response.success()  # App might have been deleted
            else:
                response.failure(f"Failed to get app details: {response.status_code}")
    
    @task(3)
    def get_categories(self):
        """Get app categories."""
        with self.client.get(
            "/api/v1/marketplace/categories",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/categories"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed to get categories: {response.status_code}")
    
    @task(2)
    def get_featured_apps(self):
        """Get featured apps."""
        with self.client.get(
            "/api/v1/marketplace/apps/featured",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/apps/featured"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Failed to get featured apps: {response.status_code}")
    
    @task(1)
    def submit_review(self):
        """Submit an app review - less frequent."""
        if not self.app_ids:
            return
        
        app_id = random.choice(self.app_ids)
        
        review_data = {
            "rating": random.randint(1, 5),
            "comment": random.choice([
                "Great app! Very useful.",
                "Good functionality but needs UI improvements.",
                "Exactly what I needed.",
                "Works as expected.",
                "Could be better."
            ])
        }
        
        with self.client.post(
            f"/api/v1/marketplace/apps/{app_id}/reviews",
            json=review_data,
            headers=self.headers,
            catch_response=True,
            name="/api/v1/marketplace/apps/{id}/reviews"
        ) as response:
            if response.status_code in (200, 201):
                response.success()
            elif response.status_code == 401:
                response.success()  # Not authenticated
            else:
                response.failure(f"Failed to submit review: {response.status_code}")


class APIUser(HttpUser):
    """Simulated API user with authentication."""
    
    wait_time = between(0.5, 2)
    
    def on_start(self):
        """Authenticate on start."""
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer test-token"
        }
    
    @task(10)
    def health_check(self):
        """Health check endpoint - frequent monitoring."""
        with self.client.get(
            "/health",
            catch_response=True,
            name="/health"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Health check failed: {response.status_code}")
    
    @task(5)
    def get_metrics(self):
        """Get metrics - monitoring."""
        with self.client.get(
            "/metrics",
            catch_response=True,
            name="/metrics"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Metrics failed: {response.status_code}")
    
    @task(3)
    def api_version_check(self):
        """Check API version."""
        with self.client.get(
            "/api/v1/version",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/version"
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Version check failed: {response.status_code}")


class AdminUser(HttpUser):
    """Simulated admin user performing management tasks."""
    
    wait_time = between(5, 15)
    
    def on_start(self):
        """Authenticate as admin."""
        self.headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer admin-token",
            "X-API-Key": "admin-api-key"
        }
    
    @task(5)
    def get_analytics(self):
        """Get analytics data."""
        with self.client.get(
            "/api/v1/admin/analytics",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/admin/analytics"
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 403:
                response.success()  # Not admin
            else:
                response.failure(f"Analytics failed: {response.status_code}")
    
    @task(3)
    def get_system_status(self):
        """Get system status."""
        with self.client.get(
            "/api/v1/admin/status",
            headers=self.headers,
            catch_response=True,
            name="/api/v1/admin/status"
        ) as response:
            if response.status_code == 200:
                response.success()
            elif response.status_code == 403:
                response.success()
            else:
                response.failure(f"Status check failed: {response.status_code}")
    
    @task(1)
    def create_app(self):
        """Create a new app."""
        app_data = {
            "name": f"Test App {random.randint(1000, 9999)}",
            "description": "A test application created during load testing",
            "category": random.choice(["productivity", "utilities", "development"]),
            "version": "1.0.0",
            "developer": "Load Test",
        }
        
        with self.client.post(
            "/api/v1/admin/apps",
            json=app_data,
            headers=self.headers,
            catch_response=True,
            name="/api/v1/admin/apps (create)"
        ) as response:
            if response.status_code in (200, 201):
                response.success()
            elif response.status_code == 403:
                response.success()
            else:
                response.failure(f"Create app failed: {response.status_code}")


# Event hooks
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, response, 
               context, exception, **kwargs):
    """Log slow requests."""
    if response_time > 1000:  # Log requests over 1 second
        print(f"SLOW REQUEST: {name} took {response_time}ms")


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Setup before test starts."""
    print("=" * 50)
    print("Starting load test")
    print("=" * 50)


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Cleanup after test stops."""
    print("=" * 50)
    print("Load test completed")
    print("=" * 50)
    
    # Print summary statistics
    if environment.runner:
        stats = environment.runner.stats
        print(f"\nTotal requests: {stats.total.num_requests}")
        print(f"Failed requests: {stats.total.num_failures}")
        print(f"Average response time: {stats.total.avg_response_time:.2f}ms")
        print(f"95th percentile: {stats.total.get_response_time_percentile(0.95):.2f}ms")
