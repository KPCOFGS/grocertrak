# Contributing to GrocerTrak

Thank you for your interest in contributing to GrocerTrak.

## Getting Started

1. Fork the repository and clone your fork
2. Install development dependencies:

```bash
uv sync --dev
```

3. Download the required datasets (see README.md for links)

## Running Tests

Tests use synthetic data and do not require downloading the full SNAP dataset.

```bash
uv run pytest tests/
```

## Reporting Issues

Open an issue on GitHub with:

- A clear description of the problem
- Steps to reproduce
- Your Python version and operating system

## Submitting Changes

1. Create a branch for your change
2. Make your changes
3. Run tests to confirm they pass
4. Submit a pull request with a clear description of what you changed and why

## Code Style

- Follow PEP 8
- Use type hints where practical
- Keep SQL queries readable with consistent formatting

## Adding Store Type Filters

To add a new store type filter, update the `GROCERY_TYPES` or `EXPANDED_TYPES` lists in `src/grocertrak/engine.py`. Each store type must match a value in the `store_type` column of the SNAP retailer dataset.

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
