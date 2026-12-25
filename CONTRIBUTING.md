# Contributing

## Dev setup

1. Fork and clone the repository
2. Create a branch:

```bash
git checkout -b feat/my-feature
```

3. Install dependencies and pre-commit hooks:

```bash
pip install -r requirements.txt
pip install pre-commit
pre-commit install
pre-commit install --hook-type commit-msg
```

4. Copy `.env.example` to `.env` and set your `API_KEY`.

5. Run the service locally:

```bash
python app.py
```

## Running tests

```bash
pytest tests/ -v
```

## Linting & formatting

```bash
ruff check .
ruff format .
ruff check --fix .
```

## Commit messages

Commit messages must follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat:     new feature
fix:      bug fix
docs:     documentation only
refactor: code change that is neither a fix nor a feature
test:     adding or updating tests
chore:    build process, dependencies
ci:       CI/CD changes
```

## Docker

Build locally:

```bash
docker build -t mbrella-auth .
docker run -p 8099:8080 -e API_KEY=changeme --security-opt seccomp=unconfined mbrella-auth
```
