<p align="left">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/brand/fathom-wordmark-light.svg" />
    <source media="(prefers-color-scheme: light)" srcset="docs/brand/fathom-wordmark-dark.svg" />
    <img alt="Fathom" src="docs/brand/fathom-wordmark-dark.svg" height="36" />
  </picture>
</p>

Fathom is a self-hosted application for running a security program. It speaks [OGRL](https://ogrl.adversity.dev) (Open Governance Reference Language), an open language for describing one.

A company runs one program. SOC 2, ISO 27001, HIPAA, NIST, and CMMC ask overlapping questions under different identifiers. That overlap usually lives in a vendor's private control library, so the program cannot leave the tool, and two tools cannot agree about the same evidence. OGRL publishes the library and the mapping rules. A control, a mapping, or a piece of evidence can move on its own. A tool can implement part of the model and still interoperate.

People author YAML they can review. Status is computed from implementations, parameters, fresh results, and unexpired evidence, so two dashboards reading the same bundle reach the same answer. A mapping that covers only part of a requirement says so.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/overview-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/overview-light.png" />
  <img alt="Fathom program overview showing control readiness, NIST SP 800-171 requirement coverage, open gaps, and recent jobs" src="docs/screenshots/overview-light.png" width="100%" />
</picture>

## What's inside

### Controls & computed status

Every control's state (`met`, `gap`, `waived`, `out of scope`) is computed by the kernel from required tests, parameter values, and evidence expiry dates. Open any control in the slide-over panel to inspect failing checks, record manual attestations, or review parameters without leaving the list.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/controls-panel-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/controls-panel-light.png" />
  <img alt="Controls list with the slide-over detail panel open on IAM-02 showing failing MFA check, evidence freshness dates, and control statement" src="docs/screenshots/controls-panel-light.png" width="100%" />
</picture>

### Transparent requirement coverage

Map your controls once and see how they satisfy NIST SP 800-171, NIST SP 800-53, SOC 2, and other frameworks. Partial mappings report `contribution` rather than pretending a requirement is fully `covered`, and unmapped gaps stand out immediately.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/requirements-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/requirements-light.png" />
  <img alt="Requirements view showing NIST SP 800-171 Revision 3 coverage across covered, gap, contribution, and unmapped states" src="docs/screenshots/requirements-light.png" width="100%" />
</picture>

### Live integrations, query sources & CEL rules

Connect AWS, Okta, and GitHub read-only to collect verifiable snapshots as evidence. Need data a built-in integration does not collect yet? Define a read-only **query source** directly from the vendor's Smithy or OpenAPI model—validate the schema and dry-run a live sample with zero code—then write a **CEL rule test** with instant preview against the latest snapshot.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/integrations-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/integrations-light.png" />
  <img alt="Integrations view showing connected AWS, GitHub, and Okta accounts, installed integration packages, and template updates" src="docs/screenshots/integrations-light.png" width="100%" />
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/query-source-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/query-source-light.png" />
  <img alt="New AWS query source editor showing ec2.DescribeSecurityGroups operation, validated schema, and live dry-run sample items" src="docs/screenshots/query-source-light.png" width="100%" />
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/rule-editor-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/rule-editor-light.png" />
  <img alt="CEL rule test editor previewing Okta strong MFA rule against the latest snapshot and listing failing users" src="docs/screenshots/rule-editor-light.png" width="100%" />
</picture>

### Markdown policies & guarded AI assistant

Author policies and procedures in a rich-text editor that reads and writes plain Markdown with SHA-256 digests on adoption. An optional AI assistant inspects live computed status and drafts policies, controls, or query sources—always behind explicit human review gates ([RFC 0003 §4](https://tools.adversity.dev/rfcs/0003-application/#4-agents)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/policy-editor-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/policy-editor-light.png" />
  <img alt="Policy rich-text editor backed by Markdown showing Information Security Policy with headings, lists, and responsibility table" src="docs/screenshots/policy-editor-light.png" width="100%" />
</picture>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/screenshots/assistant-dark.png" />
  <source media="(prefers-color-scheme: light)" srcset="docs/screenshots/assistant-light.png" />
  <img alt="AI Assistant drawer summarizing open control gaps via live kernel tool calls" src="docs/screenshots/assistant-light.png" width="100%" />
</picture>

## Quick start

Run the full local stack (PostgreSQL, SeaweedFS S3, API, seeder with starter Acme Platform data, and Next.js web UI) with Docker Compose:

```bash
docker compose up --build
open http://localhost:3000
```

Or explore the web UI in seconds against built-in fixture data (no database, API, or AWS account required):

```bash
cd web
pnpm install
pnpm dev:mock
```

See the [self-hosting guide](https://tools.adversity.dev/docs/self-hosting/) for environment variables, OIDC setup, Git snapshot export, and production deployment. Set `FATHOM_BOOTSTRAP_ADMIN_EMAILS` when using OIDC: without it, every OIDC user is a viewer and nobody can grant admin.

## Architecture & specifications

The shared standard library lives in [`adversitydotdev/ogrl-library`](https://github.com/adversitydotdev/ogrl-library) (browsable at [ogrl.adversity.dev/library](https://ogrl.adversity.dev/library/)). Once an organization pulls a pinned library revision, their database is the source of truth for their program. A scheduled export writes a git snapshot, and the running tool does not read it back. A provider can publish what a service inherits, and a customer does not retype it. The same program renders to OSCAL when a government customer needs that package.

The language specifications are published at [ogrl.adversity.dev](https://ogrl.adversity.dev) from [`ogrl-rfcs`](https://github.com/adversitydotdev/ogrl-rfcs). Fathom's design docs and operator documentation are published at [tools.adversity.dev](https://tools.adversity.dev) from [`ogrl-tooling`](https://github.com/adversitydotdev/ogrl-tooling):

- [Self-hosting guide](https://tools.adversity.dev/docs/self-hosting/)
- [Live evidence: integrations, query sources, and tests](https://tools.adversity.dev/docs/live-evidence/)
- [First-party integrations (Okta, GitHub, AWS)](https://tools.adversity.dev/docs/integrations/)
- [RFC 0001: OGRL Object Model](https://ogrl.adversity.dev/rfcs/0001-object-model/)
- [RFC 0002: Tooling and Sources of Truth](https://ogrl.adversity.dev/rfcs/0002-tooling/)
- [RFC 0003: Application Architecture](https://tools.adversity.dev/rfcs/0003-application/) (draft)
- [RFC 0004: HTTP API](https://tools.adversity.dev/rfcs/0004-http-api/) (draft), contract in [api/openapi.yaml](api/openapi.yaml)
- [RFC 0005: Integrations](https://tools.adversity.dev/rfcs/0005-integrations/) (draft)
- [RFC 0006: Query Sources](https://tools.adversity.dev/rfcs/0006-query-sources/) (draft)
- [RFC 0007: Smithy Query Sources](https://tools.adversity.dev/rfcs/0007-smithy-query-sources/) (draft)

## Estimated monthly cost

The production account in [RFC 0003](https://tools.adversity.dev/rfcs/0003-application/) is one Linux/ARM Fargate task (0.25 vCPU, 1 GB, API and web together), one single-AZ `db.t4g.micro`, 20 GB of gp3, a private S3 bucket, SSM Parameter Store, SES, and CloudWatch Logs. Figures below are AWS on-demand list prices for US East (N. Virginia) as of 9 November 2026. A month is 730 hours. The 12-month free tier is not subtracted. The two containers share one task, so vCPU and memory are billed once.

| Line | Rate | Per month |
|---|---|---|
| Fargate, 0.25 vCPU | $0.03238 per vCPU-hour | $5.91 |
| Fargate, 1 GB memory | $0.00356 per GB-hour | $2.60 |
| Public IPv4 on the task | $0.005 per hour | $3.65 |
| RDS for PostgreSQL, `db.t4g.micro` | $0.016 per hour | $11.68 |
| RDS gp3, 20 GB | $0.115 per GB-month | $2.30 |
| S3 Standard, 5 GB of evidence | $0.023 per GB-month | $0.12 |
| SSM Parameter Store, standard parameters | no charge | $0.00 |
| SES, no mail sent (`EnableMail` true with `DomainName` set; Fathom does not send yet) | $0.10 per 1,000 messages | $0.00 |
| CloudWatch Logs, under 5 GB | $0.50 per GB ingested after the included 5 GB | $0.00 |
| **Total** | | **$26.26** |

That total is the idle bill: the task and the database run all month, evidence is about 5 GB, and mail, logs, and data transfer stay inside the included amounts. The task and the database are in the same availability zone. Automated backups up to the 20 GB volume are included.

A model provider's token bill is separate. So is data transfer out past 100 GB ($0.09 per GB), backup storage past 20 GB, and mail once SES sends. The template creates the image repositories; storage there is $0.10 per GB-month and is not in the total above.

That account is [deploy/aws/template.yaml](deploy/aws/template.yaml). The first apply leaves the tasks off, so the bill is the database until images are pushed and `EnableServices` is set to true: about $13.98 of the $26.26. The same list rates price the steps past that:

| Change | Added per month |
|---|---|
| `EnableJobService` at `small` | $12.16, the second task ($8.51) and its public IPv4 ($3.65) |
| `EnableLoadBalancer` | $23.73 before any traffic: the balancer at $0.0225 per hour ($16.43) and a public IPv4 in each of two zones ($7.30). LCUs are $0.008 per LCU-hour on top. |
| `WafWebAclArn` | $0 from this stack. Associates an existing regional Web ACL with the load balancer; WAF request and rule charges bill on that ACL. |
| `EnableNatGateway` | $36.50 before any data: the gateway at $0.045 per hour ($32.85) and its public IPv4 ($3.65). Data through it is $0.045 per GB. Each task that moves private drops its own $3.65 address. The gateway bills even while no task is running. |

### ALB access logs

With `EnableLoadBalancer` and `EnableServices` true, set `AlbAccessLogBucket` to an existing S3 bucket in the same region. The stack does not create that bucket. ALB log delivery writes only to buckets that use SSE-S3 (`AES256`), not SSE-KMS or buckets with Object Lock that require KMS.

Add a bucket policy that allows the ELB log delivery service principal before deploy. Replace `BUCKET_NAME`, optional `PREFIX` (match `AlbAccessLogPrefix`, or omit the prefix segments from the object ARN when empty), and `ACCOUNT_ID` (this account):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "logdelivery.elasticloadbalancing.amazonaws.com"
      },
      "Action": "s3:PutObject",
      "Resource": "arn:aws:s3:::BUCKET_NAME/PREFIX/AWSLogs/ACCOUNT_ID/*"
    },
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "logdelivery.elasticloadbalancing.amazonaws.com"
      },
      "Action": "s3:GetBucketAcl",
      "Resource": "arn:aws:s3:::BUCKET_NAME"
    }
  ]
}
```

When `PREFIX` is empty, use `arn:aws:s3:::BUCKET_NAME/AWSLogs/ACCOUNT_ID/*` for `s3:PutObject`. CloudFormation validates delivery permissions when the load balancer is created or updated; a missing policy fails the stack.

`AlbDeletionProtection` is separate from `DeletionProtection` on the database. It defaults to `false`. Set it to `true` to block accidental ALB deletion. Set it back to `false` before deleting the stack.
| `EnableRdsProxy` | $22.30 for a `db.t4g.micro`: $0.015 per vCPU-hour and that class has 2 vCPUs ($21.90), plus $0.40 for the Secrets Manager secret the proxy requires. It bills whether or not a task is connected. |
| `EnableQueue` | $0 at one worker. SQS includes 1 million requests a month, and a long poll every 20 seconds stays under that. After the free tier, requests are $0.40 per million. |
| `LogRetentionDays` at default (30) | $0 at typical volume. Longer retention keeps more log data and can raise the $0.03 per GB-month storage charge after ingestion. |
| `RestrictTaskEgress` | $0. Replaces all-traffic task egress with TCP 443 to the internet and TCP 5432 to the database or RDS proxy security group. SSH, `git://`, and `http://` sources stop working. |
| `AlbIngressPrefixListId` | $0. When set, the load balancer accepts HTTP and HTTPS only from that customer-managed prefix list instead of `0.0.0.0/0`. |
| `EnableContainerInsights` | CloudWatch custom metrics for the cluster and tasks, typically a few dollars a month at small scale. Exact cost depends on task count and metric volume. |
| `RdsLogExports` | PostgreSQL and upgrade log ingestion to CloudWatch at $0.50 per GB after the account's included 5 GB. Connection events add volume. |

`TaskSize` and `DatabaseInstanceClass` move the two lines already in the table. `BackupRetentionDays` only changes cost if automated backup storage grows past the size of the database volume. `medium` is the next task size, 0.5 vCPU and 2 GB.

| Parameter | Default | Notes |
|---|---|---|
| `ListenerSslPolicy` | `ELBSecurityPolicy-TLS13-1-2-2021-06` | HTTPS listener cipher policy when `EnableLoadBalancer` is true. Allowed values also include `ELBSecurityPolicy-TLS13-1-2-Res-2021-06` and `ELBSecurityPolicy-TLS13-1-2-FIPS-2023-04`. |

**Upgrade note.** A stack that already has a load balancer stops accepting TLS 1.0 and TLS 1.1 on the next deploy, because the listener now sets an explicit policy instead of the ELB default. The listener updates in place; nothing is replaced.

With `RestrictTaskEgress` set to `true`, integrations and restores must use HTTPS URLs. Git over SSH, `git://` remotes, and plain `http://` library or source URLs fail at the security group.

```bash
aws ssm put-parameter \
  --name /fathom/fathom/database/password \
  --type SecureString \
  --value 'replace-with-at-least-16-characters'

aws cloudformation deploy \
  --template-file deploy/aws/template.yaml \
  --s3-bucket <staging-bucket> \
  --stack-name fathom \
  --capabilities CAPABILITY_IAM
```

Pass a bucket you can write to; `deploy` uploads the template to S3 because the file is larger than CloudFormation's 51,200 byte inline limit and S3-staged templates may be up to 1 MB.

The password cannot contain a slash, an at-sign, a quote, or a space. The stack name `fathom` is the path on the log groups and the SSM prefix. After rotating the password, deploy again with `DatabasePasswordVersion` set to the new SSM version so the database picks it up.

### Container images and ECR

By default, tasks use `ApiImageTag` and `WebImageTag` (both `latest`). To pin a running revision, set `ApiImageDigest` and/or `WebImageDigest` to the `imageDigest` from ECR (form `sha256:` plus 64 hex digits). When a digest parameter is set, the matching task definitions pull `repository@sha256:...` instead of the tag. Tags are ignored for that container until you clear the digest parameter.

```bash
DIGEST="$(aws ecr describe-images \
  --repository-name fathom/api \
  --image-ids imageTag=1.2.3 \
  --query 'imageDetails[0].imageDigest' \
  --output text)"

aws cloudformation deploy \
  --template-file deploy/aws/template.yaml \
  --s3-bucket <staging-bucket> \
  --stack-name fathom \
  --parameter-overrides "ApiImageDigest=${DIGEST}" \
  --capabilities CAPABILITY_IAM
```

`ImageTagMutability` defaults to `MUTABLE` on both repositories. Set it to `IMMUTABLE` only when you are ready to publish versioned tags; immutable repositories reject pushes that overwrite an existing tag (including `latest`).

Each repository lifecycle rule keeps only the last 10 images and expires older ones regardless of tags. A stack that pins a digest still references that image bytes in ECR; if that image is no longer among the 10 most recent pushes, lifecycle can delete it and the next task start fails the pull. Plan retention or push cadence before relying on digest pins in production.

### Optional customer-managed KMS key (`KmsKeyArn`)

The template parameter `KmsKeyArn` is empty by default and keeps today's AWS-managed encryption. Set it only when creating a new stack. It applies one customer-managed key to the evidence bucket (SSE-KMS with bucket keys), RDS, both ECR repositories, CloudWatch log groups, the RDS Proxy secret, SQS queues, and SecureStrings the task writes under the harness prefix (`FATHOM_KMS_KEY_ID`).

Changing `KmsKeyArn` on an existing stack replaces the RDS instance and both ECR repositories. S3 default encryption, SQS, log groups, and the proxy secret update in place. There is no migration guide.

Create the database password and any OIDC client secret with the same key before the first deploy when `KmsKeyArn` is set. Mixed keys (aws/ssm for an existing parameter and a CMK on the task role) prevent task startup.

The key lives outside the stack. Its key policy must allow AWS to use the key on your behalf. Replace `REGION`, `ACCOUNT_ID`, and the execution role ARN after the stack exists (or use the account root principal and scope use through IAM only). Example statements:

```json
[
  {
    "Sid": "AllowKeyAdministration",
    "Effect": "Allow",
    "Principal": { "AWS": "arn:aws:iam::ACCOUNT_ID:root" },
    "Action": "kms:*",
    "Resource": "*"
  },
  {
    "Sid": "AllowCloudWatchLogs",
    "Effect": "Allow",
    "Principal": { "Service": "logs.REGION.amazonaws.com" },
    "Action": [
      "kms:Encrypt",
      "kms:Decrypt",
      "kms:ReEncrypt*",
      "kms:GenerateDataKey*",
      "kms:CreateGrant",
      "kms:DescribeKey"
    ],
    "Resource": "*",
    "Condition": {
      "ArnLike": {
        "kms:EncryptionContext:aws:logs:arn": "arn:aws:logs:REGION:ACCOUNT_ID:log-group:*"
      }
    }
  },
  {
    "Sid": "AllowEcsExecutionRole",
    "Effect": "Allow",
    "Principal": { "AWS": "arn:aws:iam::ACCOUNT_ID:role/STACK_NAME-ExecutionRole-XXXX" },
    "Action": ["kms:Decrypt", "kms:Encrypt", "kms:GenerateDataKey"],
    "Resource": "*"
  },
  {
    "Sid": "AllowRds",
    "Effect": "Allow",
    "Principal": { "Service": "rds.amazonaws.com" },
    "Action": [
      "kms:Encrypt",
      "kms:Decrypt",
      "kms:CreateGrant",
      "kms:GenerateDataKey*",
      "kms:DescribeKey"
    ],
    "Resource": "*"
  }
]
```

S3, SQS, Secrets Manager, and ECR reach the key through the task and execution IAM policies when `KmsKeyArn` is set. The execution role name includes a CloudFormation suffix; read it from the stack resources tab or `aws cloudformation describe-stack-resources`.

### Stack outputs

After deploy, read outputs with `aws cloudformation describe-stacks --stack-name fathom --query 'Stacks[0].Outputs'`. Conditional outputs appear only when their parameter set enables the resource.

| Output | When present | Purpose |
| --- | --- | --- |
| `VpcId` | always | VPC for flow logs, peering, or wrapper stacks |
| `VpcCidr` | always | VPC-CIDR for security reviews |
| `PrivateSubnetIds` | always | Comma-separated private subnet IDs |
| `PublicSubnetIds` | always | Comma-separated public subnet IDs |
| `ApiSecurityGroupId` | always | Task security group for API and web |
| `JobSecurityGroupId` | `EnableJobService` true | Task security group for jobs |
| `DatabaseSecurityGroupId` | always | RDS instance security group |
| `ProxySecurityGroupId` | `EnableRdsProxy` true | RDS proxy security group |
| `NatGatewayId` | `EnableNatGateway` true | NAT gateway for private tasks |
| `TaskRoleArn` | always | Runtime IAM role for tasks |
| `ExecutionRoleArn` | always | Fargate execution role |
| `ClusterArn` | always | ECS cluster ARN |
| `ApiLogGroupName` | always | API container log group |
| `WebLogGroupName` | always | Web container log group |
| `JobLogGroupName` | always | Job container log group |
| `BucketName` | always | Evidence and policy S3 bucket |
| `ApiRepositoryUri` | always | ECR URI for the API image |
| `WebRepositoryUri` | always | ECR URI for the web image |
| `ConfigurationPrefix` | always | SSM prefix for secrets and TLS |
| `DatabaseEndpoint` | always | PostgreSQL hostname |
| `ClusterName` | always | ECS cluster name |
| `ServiceName` | services on, no ALB | API ECS service name |
| `ServiceNameBehindLoadBalancer` | ALB without NAT | API service behind ALB |
| `ServiceNamePrivate` | ALB with NAT | API service in private subnets |
| `JobServiceName` | job on, no NAT | Job ECS service name |
| `JobServiceNamePrivate` | job and NAT on | Job service in private subnets |
| `QueueUrl` | `EnableQueue` true | SQS queue for background jobs |
| `ProxyEndpoint` | `EnableRdsProxy` true | RDS Proxy endpoint |
| `LoadBalancerDnsName` | `EnableLoadBalancer` true | ALB DNS name |
| `ApplicationUrl` | ALB with Route 53 alias | HTTPS URL when `HostedZoneId` is set |
| `SesDkimName1` through `SesDkimValue3` | `DomainName` set | DKIM CNAME records for SES |

### FIPS endpoints (`UseFipsEndpoints`)

Set `UseFipsEndpoints` to `true` to place `AWS_USE_FIPS_ENDPOINT=true` on the API and job `fathom` containers. That steers the kernel's boto3 clients (S3, SSM, SQS, STS, and SES when mail is configured) toward [FIPS endpoints](https://aws.amazon.com/compliance/fips/). The parameter does not change the load balancer, ECS agent traffic, or the live AWS evidence integration until [fathom-aws#3](https://github.com/adversitydotdev/fathom-aws/issues/3) ships; that integration is expected to read the same environment variable.

The cost table above uses US East (N. Virginia). In that region, those kernel services each have a FIPS hostname on the AWS page. Outside `us-east-1`, `us-east-2`, `us-west-1`, and `us-west-2`, many of them have no regional FIPS endpoint; check the table for your deployment region before enabling the flag. IAM FIPS is the global `iam-fips.amazonaws.com` hostname (relevant to live evidence for EC2, RDS, KMS, CloudTrail, and GuardDuty once fathom-aws honors the variable).

`AWS_USE_FIPS_ENDPOINT` on the task definition does not switch ECS-managed paths:

| Path | Service | Notes |
|---|---|---|
| Container image pull | ECR | Execution role, Fargate agent |
| Container logs | CloudWatch Logs | `awslogs` driver |
| Injected secrets | SSM Parameter Store | Execution role at task start |
| OIDC client secret | SSM Parameter Store | Same, when OIDC is configured |

VPC interface endpoints for those paths are left to a wrapping stack (for example the CMMC enclave).

## Standard Library & CLI Toolchain

Catalog import, strict YAML 1.2 linting/formatting, bundle packing, and OSCAL 1.2.3 rendering are provided by [`adversitydotdev/ogrl-rs`](https://github.com/adversitydotdev/ogrl-rs) (consumed in-process via the `ogrl-rs` Python wheel and available as the standalone `ogrl` CLI).

```bash
# Regenerate pinned NIST SP 800-53 Rev 5 and SP 800-171 Rev 3 catalogs (with assessment objectives)
ogrl import nist --out ../ogrl-library/library

# Validate strict YAML 1.2 authoring rules and RFC 0001 §7.20 constraints
ogrl lint ../ogrl-library/library --profile library
```

By default, `FATHOM_LIBRARY_REPO` pulls from `https://github.com/adversitydotdev/ogrl-library` (or uses a local `../ogrl-library/library` checkout during development). In air-gapped or restricted deployments, set `FATHOM_LIBRARY_URI` to an `s3://` or `https://` `.tar.gz` of that repository at one commit, plus `FATHOM_LIBRARY_SHA256`. The archive must include a top-level `COMMIT` file (recorded on library pull) and a `library/` tree.
