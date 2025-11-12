# Project Structure

```
git_agent/
├── app/                          # Main application package
│   ├── __init__.py
│   ├── main.py                   # FastAPI application
│   ├── config.py                 # Configuration management
│   ├── database.py               # Database connection
│   ├── models.py                 # SQLAlchemy models
│   ├── schemas.py                # Pydantic schemas
│   ├── celery_app.py             # Celery configuration
│   ├── tasks.py                  # Celery tasks
│   ├── redis_client.py           # Redis client
│   └── agents/                   # LangGraph agents
│       ├── __init__.py
│       ├── state.py              # Agent state definition
│       ├── tools.py              # Agent tools (GitHub API)
│       └── graph.py              # LangGraph workflow
│
├── alembic/                      # Database migrations
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
│       └── 001_initial_migration.py
│
├── tests/                        # Test suite
│   ├── __init__.py
│   └── test_api.py
│
├── docker-compose.yml            # Local development services
├── Dockerfile                    # Container image
├── render.yaml                   # Render.com deployment config
├── requirements.txt              # Python dependencies
├── pyproject.toml                # Project metadata
├── alembic.ini                   # Alembic configuration
├── setup.sh                      # Setup script
├── .env.example                  # Environment variables template
├── .gitignore
├── .dockerignore
├── README.md                     # Main documentation
├── QUICKSTART.md                 # Quick start guide
├── LICENSE                       # MIT License
└── PROJECT_STRUCTURE.md          # This file
```

## Key Components

### FastAPI Application (`app/main.py`)
- REST API endpoints
- Rate limiting
- Health checks
- Job management

### LangGraph Agent (`app/agents/`)
- **Single Tutorial Agent** - Orchestrates entire workflow
- **5 Tools**:
  1. `search_github_repositories` - Searches GitHub
  2. `analyze_repository_structure` - Analyzes repo structure
  3. `get_repository_code_samples` - Extracts code samples
  4. `synthesize_patterns` - Extracts patterns
  5. `calculate_quality_score` - Validates quality

### Celery Tasks (`app/tasks.py`)
- Background job processing
- Tutorial generation orchestration

### Database (`app/models.py`)
- Job tracking
- Result storage
- Status management

### Configuration (`app/config.py`)
- Environment variable management
- Settings validation
- Free tier optimizations

