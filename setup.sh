#!/bin/bash
# Setup script for Tutorial Generator

set -e

echo "🚀 Setting up Tutorial Generator..."

# Install uv if not present
if ! command -v uv &> /dev/null; then
    echo "📥 Installing uv..."
    curl -LsSf https://astral.sh/uv/install.sh | sh
    export PATH="$HOME/.cargo/bin:$PATH"
fi

# Check Python version
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python version: $python_version"

# Create virtual environment and install dependencies using uv sync
echo "📦 Creating virtual environment and installing dependencies with uv..."
uv sync

# Copy .env.example to .env if it doesn't exist
if [ ! -f .env ]; then
    echo "📝 Creating .env file from .env.example..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your API keys!"
fi

# Start Docker services
echo "🐳 Starting Docker services..."
docker-compose up -d

# Wait for services to be ready
echo "⏳ Waiting for services to be ready..."
sleep 5

# Run migrations
echo "🗄️  Running database migrations..."
alembic upgrade head

echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env and add your ANTHROPIC_API_KEY and GITHUB_TOKEN"
echo "2. Activate virtual environment: source .venv/bin/activate"
echo "3. Start FastAPI server: uvicorn app.main:app --reload"
echo "4. In another terminal, start Celery worker: celery -A app.celery_app worker --loglevel=info"

