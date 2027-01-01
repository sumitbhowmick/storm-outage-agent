# 22. Keep the trace in an open standard, and make the viewer optional

**Evidence:** Compared on paper, sending tested

## Decision

Record with OpenTelemetry and its names for AI calls. Our own tables answer the daily questions. Anyone who wants graphs can send the same trace to a viewer. Arize Phoenix is the suggested one. Neither LangSmith nor Langflow is used.

## Why

The project must run without an account or a cost, and nobody should be tied to one product. With a standard format, the viewer can change without changing the code.

## Evidence

What I found in January 2027. Prices and licences change, so check them.

| Tool | What it is | Cost and account | Runs on your computer | Fit |
|---|---|---|---|---|
| [Phoenix](https://github.com/Arize-ai/phoenix) | Viewer made for AI agents | Free, no account. Elastic License 2.0: free to use, but not to sell as a service | Yes, one Python program | Best. It [reads the standard names](https://arize.com/docs/phoenix/release-notes/05-2026/05-15-2026-otel-semconv-conversion) |
| [Langfuse](https://langfuse.com/self-hosting) | The same, with prompt management | Free to host yourself | Yes, but it needs Docker and several services. Its [suggested minimum](https://langfuse.com/self-hosting/deployment/infrastructure/containers) adds up to about 21 GB of memory | Good for a team |
| [LangSmith](https://www.langchain.com/pricing) | The same, from the makers of LangGraph | Account needed. 5,000 traces a month free | I found no free way | Strong with LangGraph, but the data leaves the computer |
| [Jaeger](https://www.jaegertracing.io/) | General trace viewer | Free, Apache 2.0 | Yes | Shows calls and times, and isn't made for prompts and tokens |
| [Grafana](https://grafana.com/docs/opentelemetry/docker-lgtm/) | Dashboards for any system | Free | Yes, with Docker | Best beside other systems of a company |
| [Langflow](https://github.com/langflow-ai/langflow) | Builds flows by drag and drop | Free, MIT | Yes | Another kind of tool. It would replace the workflow, not observe it |

A [test](../../tests/test_trace.py) receives a trace over the standard protocol. Recording adds about 0.16 seconds to a storm with 10 faults, which makes 216 entries.

## Cost

Our tables have no graphs or history. Phoenix has not been run with this project yet, so its fit is a judgement from its documentation.

## Also considered

The table above.

## Learned

The first version looked complete and was wrong in three ways: a refused tool call counted as a success, waiting for the limit counted as the model's time, and parallel steps lost lines in the file. I found the lost lines only because the page said 28 and the file said 27. So compare two independent counts.

## Look again if

several people work on the project, or old and new runs must be compared over months.
