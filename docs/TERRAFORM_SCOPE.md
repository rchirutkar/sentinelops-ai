# Terraform Scope

## Scope Boundary

Terraform is within the project's future scope for an AWS sandbox, but it is not implemented yet.

- **Documentation and planned design:** in scope now; this file and architecture/deployment documents describe the future boundary.
- **Actual Terraform configuration:** not yet implemented in `infrastructure/terraform/`; no `.tf` files are created for the current phase.
- **Future AWS provisioning:** deferred and requires separate explicit approval.

- No `terraform init`, `plan`, `apply`, or `destroy` is run during planning or the initial implementation phase unless explicitly approved.
- No AWS account, credentials, resources, or state backend are created.
- No production AWS or application connectivity is used.

## Potential Future Modules

- Demo VPC and isolated subnets.
- ECS or EC2 compute for the demo service.
- RDS or S3 use only if needed; SQLite/local storage remains default.
- CloudWatch or synthetic log delivery.
- Private networking and access controls.

These modules are optional, unimplemented, and outside mandatory capstone scope.
