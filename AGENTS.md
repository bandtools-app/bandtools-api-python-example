# Repository Guidelines

## Project Overview

This repository is example Python code for using the BandTools REST API. Keep it readable and practical for developers who want to adapt the code for their own integrations.

## Development Commands

- Install development dependencies with `python -m pip install -e ".[dev]"`.
- Run tests with `python -m unittest` or `pytest`.
- Run linting with `ruff check .`.
- Run type checking with `mypy`.

## Code Style

- Support Python 3.10 and newer.
- Prefer explicit, typed, dependency-light code.
- Keep resource methods small and named after BandTools API resources.
- Centralize HTTP behavior, authentication, response parsing, and error handling in `bandtools_client/transport.py`.
- Put endpoint-specific methods in the appropriate file under `bandtools_client/resources/`.
- Do not add generated OpenAPI client output to this example repository.

## Testing

- Add focused unit tests for every new public client behavior.
- Mock network access; unit tests must not call the live BandTools API.
- Cover error handling for non-2xx API responses and connection failures when changing request behavior.

## Documentation

- Use UK spelling in prose, comments, test names, and documentation where practical.
- Keep `README.md` aligned with the public API exposed by `bandtools_client`.
- Make it clear that this repository is example code, not an official SDK.
