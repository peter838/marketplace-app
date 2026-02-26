# AWS Infrastructure - Terraform

Infrastructure as Code for Marketplace Apps platform on AWS.

## Architecture

```
┌─────────────────┐     ┌─────────────────┐     ┌─────────────────┐
│   CloudFront    │────▶│   S3 Bucket     │     │   API Gateway   │
│      (CDN)      │     │  (Frontend)     │     │   (HTTP API)    │
└─────────────────┘     └─────────────────┘     └────────┬────────┘
                                                         │
                                                         ▼
                                              ┌─────────────────┐
                                              │  Lambda Function│
                                              │  (FastAPI)      │
                                              └────────┬────────┘
                                                       │
                              ┌────────────────────────┼────────────────────────┐
                              │                        │                        │
                              ▼                        ▼                        ▼
                       ┌─────────────┐        ┌─────────────┐          ┌─────────────┐
                       │  RDS MySQL  │        │ElastiCache  │          │    S3       │
                       │  (Primary)  │        │   Redis     │          │  (Assets)   │
                       └─────────────┘        └─────────────┘          └─────────────┘
```

## Resources Created

| Resource | Purpose | Estimated Cost (Dev) |
|----------|---------|---------------------|
| VPC | Networking | Free |
| RDS MySQL (db.t3.micro) | Database | ~$15/mo |
| ElastiCache Redis (t3.micro) | Cache/Queue | ~$15/mo |
| Lambda | API Backend | ~$5/mo (low usage) |
| API Gateway | HTTP API | ~$3/mo |
| S3 | Frontend hosting + assets | ~$1/mo |
| CloudFront | CDN | ~$5/mo |
| **Total** | | **~$45/mo** |

## Prerequisites

1. AWS CLI installed and configured
2. Terraform >= 1.5.0
3. S3 bucket for Terraform state (create manually first)

## Setup

### 1. Create Terraform State Bucket

```bash
aws s3 mb s3://marketplace-apps-terraform-state --region ap-southeast-1
aws s3api put-bucket-versioning \
  --bucket marketplace-apps-terraform-state \
  --versioning-configuration Status=Enabled
```

### 2. Configure Variables

```bash
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values
```

### 3. Deploy Infrastructure

```bash
terraform init
terraform plan
terraform apply
```

## Outputs

After deployment, you'll get:

- `cloudfront_domain_name` - Your frontend URL
- `cloudfront_distribution_id` - For cache invalidation
- `api_gateway_endpoint` - Your API URL (set as VITE_API_URL)
- `rds_endpoint` - Database connection string
- `redis_endpoint` - Redis connection string
- `ecr_repository_url` - Push Docker images here

## GitHub Actions Integration

The CI/CD workflows use these outputs:

1. **Frontend Deploy**: Uses `cloudfront_distribution_id` for cache invalidation
2. **Backend Deploy**: Uses `ecr_repository_url` for Docker push
3. **Environment Variables**: Uses `api_gateway_endpoint` for VITE_API_URL

## Destroy Infrastructure

⚠️ **Warning**: This will delete all resources!

```bash
terraform destroy
```

## Troubleshooting

### Lambda VPC Cold Start
- First invocation after deployment may be slow (VPC initialization)
- Subsequent invocations are fast

### RDS Connection Issues
- Check security group rules
- Verify Lambda is in the same VPC
- Check database credentials

### CloudFront Cache
- Invalidate cache after deployment: `aws cloudfront create-invalidation --distribution-id XXX --paths "/*"`
