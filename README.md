# HackathonPrep

## Connectivity check

Run `python check.py` to check Azure OpenAI, Azure SQL, and Cosmos DB. The
OpenAI check uses the Responses API and requires `AZURE_OPENAI_ENDPOINT` to
be the base URL ending in `/openai/v1/` (not `/responses`),
`AZURE_OPENAI_API_KEY`, and `AZURE_OPENAI_DEPLOYMENT` in `.env`. The
deployment must support the Responses API. This sends a real model request
and may incur a charge.