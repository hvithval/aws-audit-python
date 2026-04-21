# AWS AUDIT TEMPLATE

## Overview
A series of templates to run "nodejs", "yarn" and "composer" audits, creates an output report and then uploads it to the "audit-reporting-gitlab" S3 bucket in the GCDTech:Reporting account (id: 798555099314).


### Prerequisites
1) Within your `gitlab-ci.yml` file the stage "test" must be added if not already in there, and add the `include` block to include the "< nodejs|yarn|composer >_audit_template.yml" template. If the "include" block is already there just add the template.

```
# The "test" stage needs to be added if not yet in there
stages:
  - build
  - deploy
  - infrastructure
  - test


# Add the "include" block to include the template, example for composer
include:
  - https://deploy.gcd.tech/aws/audit/v1/composer_audit_template.yml
```
