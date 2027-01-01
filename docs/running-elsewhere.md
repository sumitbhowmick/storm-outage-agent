# Running it elsewhere

## In the browser, with GitHub Codespaces

[Open a codespace](https://codespaces.new/sumitbhowmick/storm-outage-agent), wait for the setup to finish, and run:

```
uv run python -m storm.agents.live --stand-in
```

GitHub then offers to open the page. The port is private, so only you can reach it. It uses your own Codespaces hours: GitHub's free plan has a [monthly limit](https://docs.github.com/en/billing/concepts/product-billing/github-codespaces). Stop the codespace when you are done.

## In a container

```
docker build -t storm .
docker run -p 127.0.0.1:8000:8000 storm
```

Then open http://localhost:8000. The image holds the grid and the search model, so it starts without a network connection. The `127.0.0.1` matters: without it, others on your network could open the page and approve a plan.

## In Azure

**This has not been deployed.** The code in [infra](../infra/main.tf) describes one small Azure Container App.

| Choice | Reason |
|---|---|
| Only listed addresses can open the page | It has no sign-in. An empty list or the whole internet is refused |
| It stops when nobody visits | No computing cost while idle |
| Never more than one copy | The storm lives in memory, so two copies would show different storms |
| The AI key stays in Azure Key Vault, and the app reads it with its own identity | The key is in no file, no image and no Terraform state |
| A budget with email warnings | It warns and doesn't stop the spending. Only `terraform destroy` does |

When the app stops, its record of decisions is lost with it. A longer trial would need storage outside the container.

## How this is tested

On each change to these files, [GitHub](../.github/workflows/elsewhere.yml) does three things:

- **Codespaces:** builds the same environment and runs the tests of the workflow and the live page in it. The forwarded address itself can only be tried in a real codespace, which hasn't been done yet.
- **Container:** starts the image without a network, with 1 processor and 2 GB of memory. It waits for a plan, and checks that an unknown address is refused. On 1 January 2027 it used 369 MB of memory, and the image was 1.2 GB.
- **Azure:** checks the code, and tests the plan against a pretend Azure. That finds mistakes in the rules above, and can't show that Azure would accept everything.
