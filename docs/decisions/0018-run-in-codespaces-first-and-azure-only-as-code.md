# 18. Run in Codespaces first, and Azure only as code

**Evidence:** Tested, not deployed

## Decision

Anyone can open the project in GitHub Codespaces and run it there. A container and a Terraform setup for Azure Container Apps are written and tested, but nothing has been created in Azure.

## Why

A visitor should see it work without installing anything or paying. Azure costs money, and a demo doesn't need it.

## Evidence

GitHub builds the same environment that Codespaces uses and runs the workflow tests in it. It also starts the container without a network connection, and checks the Terraform plan against a pretend Azure. See [running it elsewhere](../running-elsewhere.md).

## Cost

A pretend Azure accepts things that the real one may refuse. Until someone deploys it, this is untested code.

## Also considered

- *Kubernetes:* more control than one small container needs.
- *A virtual machine:* costs money while idle, and has to be updated by hand.
- *Azure's own registry:* costs extra each month. A public image on GitHub is enough.

## Learned

Moving to another computer changes who can reach the page. Without a sign-in, the address list is the only protection, so the setup refuses an empty list or the whole internet.

## Look again if

the demo must be open to everyone. Then it needs a sign-in, or a version that can only be watched.
