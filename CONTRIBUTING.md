# Contributing to FarsiEPUB

Thank you for your interest in contributing to FarsiEPUB! This project aims to build the best Persian/Farsi OCR-to-EPUB converter, and community contributions are welcome.

## How to Contribute

### Reporting Bugs

- Use [GitHub Issues](../../issues) to report bugs
- Search existing issues first to avoid duplicates
- Include: steps to reproduce, expected vs actual behavior, environment details (OS, browser, Docker version)
- If the bug involves a specific PDF/image, describe the document characteristics (scanned, searchable, page count)

### Suggesting Features

- Open a [GitHub Issue](../../issues) with the "Feature Request" label
- Describe the problem you're trying to solve
- Propose a solution and any alternatives you've considered

### Submitting Code

1. **Fork** the repository
2. **Create a branch** from `main`:
   - `feature/description` for new features
   - `fix/description` for bug fixes
   - `docs/description` for documentation
3. **Make your changes** following the code style guidelines below
4. **Test your changes** locally with `docker compose up --build`
5. **Commit** using conventional commit messages (see below)
6. **Open a Pull Request** against `main`

## Development Setup

```bash
git clone https://github.com/YOUR_USERNAME/farsiEpubConverter.git
cd farsiEpubConverter
cp .env.example .env
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- MinIO Console: http://localhost:9011
- Flower (Celery monitor): http://localhost:5555

## Code Style

### Python (Backend)

- Follow PEP 8
- Use type hints where practical
- Keep business logic out of views -- use services/utilities
- Add logging for important operations

### TypeScript (Frontend)

- Follow the existing ESLint configuration
- Use TypeScript interfaces for API responses
- Prefer functional components with hooks
- Use Tailwind CSS for styling

## Commit Messages

Use conventional commit format:

```
type: short description

Optional longer description.
```

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`

Examples:
- `feat: add PaddleOCR engine implementation`
- `fix: handle empty pages in EPUB export`
- `docs: update API endpoint documentation`

## Code Review

- All PRs require at least one review before merging
- Keep PRs focused -- one feature or fix per PR
- Respond to review feedback promptly
- Be respectful and constructive in reviews

## License

By contributing to FarsiEPUB, you agree that your contributions will be licensed under the [AGPL-3.0 License](LICENSE). This means your code will be open source and any derivative works used as a network service must also be open source.
