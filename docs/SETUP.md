# Setup
Install Git and Docker Desktop (Windows WSL2/Linux containers; macOS correct CPU; Linux Docker Engine + Compose v2). No local Node or Python required.
git clone https://github.com/Prittstick22/NetFlow.git
cd NetFlow
Windows PowerShell: Copy-Item .env.example .env
macOS/Linux: cp .env.example .env
docker compose config --quiet
docker compose up --build -d
Optional n8n: docker compose --profile automation up -d
Open http://localhost:5173, http://localhost:8000/health, http://localhost:8000/docs, http://localhost:5678 (optional). Create local n8n owner account.
docker compose exec backend python -m pytest -q
docker compose exec frontend npm run build
Switch to assigned branch per TEAM.md. Pull before work; PR into develop. SQLite persists in backend_data. Local secrets directory mounted read-only; create devnet-only wallet files when authorized. Do not commit keys. After editing .env, recreate affected containers. Logs: docker compose logs -f. Stop: docker compose --profile automation down (avoid -v unless deleting local data intentionally). Ports bound to loopback. If frontend dependencies change, run npm install inside frontend container. Check Docker daemon if startup fails. n8n image tag must be verified; core independent of n8n.