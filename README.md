# Data Contract Agent - AI-Powered Self-Healing Data Pipeline

> 🤖 Automatically detect database schema changes and intelligently repair affected views using AI

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Powered by Gemini](https://img.shields.io/badge/Powered%20by-Gemini-blue)](https://ai.google.dev/)

---

## 🎯 Overview

Data Contract Agent is an LLM-powered self-healing data pipeline system. When database schema changes occur, it can:

- **Auto-detect** schema changes in upstream tables (column renames, additions, deletions, type changes)
- **Smart analyze** to find impacted downstream views (no manual dependency configuration needed)
- **AI-generate** SQL fix statements
- **Autonomous decision** using ReAct pattern - AI plans and executes repair workflows independently
- **Human approval** optional manual approval mode for safety

**Core Value**: Free data engineers from tedious schema change maintenance, allowing them to focus on more valuable work.

---

## ✨ Key Features

### 🧠 AI Reasoning Engine
- **ReAct Pattern**: AI autonomously thinks → acts → observes → thinks in a loop
- **Context-aware**: Understands table structures, view definitions, and change history
- **Intelligent fixes**: Not just renames, but handles complex type conversions and logic adjustments

### 🔍 Zero-Config Dependency Discovery
- **Auto-scan**: Automatically discovers dependencies via PostgreSQL system tables (`pg_depend`)
- **No naming conventions**: No need for tables to start with `upstream_` or `downstream_`
- **Real-time updates**: Rediscovers latest dependencies on every run

### 📸 Schema Snapshot System
- **History tracking**: Saves each schema state to `schema_history` table
- **Change comparison**: Precisely identifies column additions, deletions, renames, type changes
- **Incremental detection**: Only detects changes since last snapshot

### 🌐 Interactive Web UI
- **Monitoring dashboard**: Real-time view of all tables, views, and change history
- **SQL editor**: Execute SQL online, AI auto-generates fix suggestions
- **One-click fix**: Preview AI-generated SQL and apply with a click

### 🛡️ Safe & Reliable
- **Manual approval mode**: AI generates fixes, waits for human confirmation
- **Auto-apply mode**: For test environments or when you trust the AI
- **Syntax validation**: AI validates SQL syntax before execution
- **Failure rollback**: Execution failures don't affect system stability

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    User Interface                        │
├──────────────────────┬──────────────────────────────────┤
│   CLI Mode           │   Web UI (FastAPI)              │
│   python run_agent.py │   http://localhost:8000         │
└──────────┬───────────┴──────────┬───────────────────────┘
           │                      │
           └──────────────────────┘
                      │
                      ▼
     ┌────────────────────────────────────────┐
     │         AI Reasoning Agent              │
     │         (ReAct Loop)                   │
     └─────┬──────────────────────────────────┘
           │
           ├─► Scan Tables (db.py)
           │   └─► Get all tables and views
           │
           ├─► Discover Dependencies (metadata.py)
           │   └─► Query pg_depend system tables
           │
           ├─► Detect Changes (schema_diff.py)
           │   └─► Compare current schema vs snapshots
           │
           ├─► Test Views (db.py)
           │   └─► Execute SELECT to check if broken
           │
           ├─► Generate Fix (llm.py)
           │   └─► Gemini AI generates SQL
           │
           ├─► Validate SQL (llm.py)
           │   └─► AI checks syntax
           │
           ├─► Apply Fix (db.py)
           │   └─► Execute CREATE OR REPLACE VIEW
           │
           └─► Update Snapshot (schema_diff.py)
               └─► Save new schema state
```

---

## 🚀 Quick Start

### Prerequisites

- Python 3.10+
- PostgreSQL 12+
- Google Gemini API Key ([Get one here](https://ai.google.dev/))

### Installation

```bash
# 1. Clone repository
git clone <your-repo>
cd data-contract-agent

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp env.example .env
# Edit .env file with your database credentials and Gemini API Key

# 4. Start database (using Docker)
docker-compose up -d

# 5. Initialize demo data
docker exec hack-pg psql -U hack -d hackdb -f /docker-entrypoint-initdb.d/init.sql
```

### Run the Agent

```bash
# Option 1: AI Reasoning mode (manual approval)
python run_agent.py

# Option 2: Auto-apply mode
python run_agent.py --auto

# Option 3: Web UI
python run_agent.py --web
# Visit http://localhost:8000
```

---

## 💡 Use Cases

### Scenario 1: Routine Schema Change

```bash
# Data analyst modifies upstream table
ALTER TABLE upstream_orders ADD COLUMN priority INT;

# Run agent
python run_agent.py

# Agent output:
# ✅ Detected: upstream_orders added priority column
# ✅ Found 2 impacted views
# ✅ Views still working (new column doesn't affect existing queries)
# ✅ Updated schema snapshot
```

### Scenario 2: Breaking Change

```bash
# Rename column (breaks views)
ALTER TABLE upstream_orders RENAME COLUMN amount TO order_amount;

# Run agent
python run_agent.py

# Agent output:
# ✅ Detected column rename: amount → order_amount
# ✅ Found 2 impacted views
# ❌ downstream_orders_view is BROKEN
# 🤖 AI generated fix SQL:
#    CREATE OR REPLACE VIEW downstream_orders_view AS
#    SELECT id, email_address AS email, order_amount AS amount, created_at
#    FROM upstream_orders;
# 
# ❓ Apply this fix? (yes/no): yes
# ✅ Fix applied successfully
```

### Scenario 3: Interactive Web UI

```bash
# Start Web UI
python run_agent.py --web

# 1. Visit SQL Editor: http://localhost:8000/sql-editor
# 2. Enter SQL: ALTER TABLE upstream_orders DROP COLUMN created_at CASCADE;
# 3. Click "Execute & Generate Fixes"
# 4. Review AI-generated fix suggestions
# 5. One-click apply fixes
```

---

## 🛠️ Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **AI Engine** | Google Gemini 2.5 Flash | Reasoning, SQL generation, validation |
| **Backend** | FastAPI | Web API and UI service |
| **Database** | PostgreSQL 16 | Data storage and system table queries |
| **Dependency Discovery** | pg_depend, pg_class | Auto-discover view dependencies |
| **Terminal UI** | Rich | Beautiful command-line output |
| **Containerization** | Docker Compose | Quick demo environment setup |

---

## 📁 Project Structure

```
data-contract-agent/
├── run_agent.py              # Entry point
├── src/
│   ├── reasoning_agent.py    # ⭐ AI reasoning engine (ReAct)
│   ├── llm.py                # Gemini API integration
│   ├── metadata.py           # Dependency discovery & management
│   ├── schema_diff.py        # Schema change detection
│   ├── db.py                 # Database operations
│   ├── config.py             # Configuration management
│   └── web.py                # Web UI server
├── templates/                # HTML templates
│   ├── dashboard.html        # Monitoring dashboard
│   └── sql_editor.html       # SQL editor
├── sql/
│   └── init.sql              # Demo database initialization
├── docker-compose.yml        # Docker configuration
├── requirements.txt          # Python dependencies
└── .env                      # Environment variables
```

---

## 🔧 Configuration

### Environment Variables (`.env`)

```bash
# Database Configuration
DATABASE_HOST=localhost
DATABASE_PORT=5432
DATABASE_NAME=hackdb
DATABASE_USER=hack
DATABASE_PASSWORD=pass

# Gemini API
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=gemini-2.5-flash

# Agent Behavior
AGENT_MODE=manual              # manual or auto
CHECK_INTERVAL_SECONDS=30      # Interval for continuous monitoring (seconds)
```

---

## 🎓 How It Works

### 1. Dependency Discovery (Zero Config)

```sql
-- Agent automatically runs this query to discover dependencies
SELECT DISTINCT
    dependent_view.relname AS view_name,
    source_table.relname AS depends_on_table
FROM pg_depend
JOIN pg_rewrite ON pg_depend.objid = pg_rewrite.oid
JOIN pg_class as dependent_view ON pg_rewrite.ev_class = dependent_view.oid
JOIN pg_class as source_table ON pg_depend.refobjid = source_table.oid
WHERE dependent_view.relkind = 'v'  -- Views only
  AND source_table.relkind = 'r'    -- Depends on tables
```

**Example result**:
```
✅ downstream_orders_view → [upstream_orders]
✅ customer_orders_view → [upstream_orders, upstream_customers]
```

### 2. Schema Change Detection

```python
# First run: Save snapshot
schema_snapshot = {
    "id": {"type": "integer", "nullable": False},
    "email": {"type": "varchar(255)", "nullable": False},
    "amount": {"type": "numeric(10,2)", "nullable": False}
}

# Second run: Detect changes
current_schema = {
    "id": {"type": "integer", "nullable": False},
    "email_address": {"type": "varchar(255)", "nullable": False},
    "amount": {"type": "numeric(10,2)", "nullable": False}
}

# Agent detects:
# ⚠️ Column 'email' renamed to 'email_address'
```

### 3. AI Reasoning Loop (ReAct)

```
Iteration 1:
  Thought: "Need to get all upstream tables"
  Action: get_upstream_tables()
  Observation: "Found 4 tables"

Iteration 2:
  Thought: "Check first table for changes"
  Action: detect_schema_changes("upstream_orders")
  Observation: "Found 1 change: column email → email_address"

Iteration 3:
  Thought: "Find impacted views"
  Action: find_impacted_views("upstream_orders")
  Observation: "Found 2 views"

Iteration 4:
  Thought: "Test if view is broken"
  Action: test_view("downstream_orders_view")
  Observation: "View is BROKEN: column email does not exist"

Iteration 5:
  Thought: "Generate fix SQL"
  Action: generate_fix_sql(view="downstream_orders_view", table="upstream_orders")
  Observation: "SQL generated"

Iteration 6:
  Thought: "Submit for approval"
  Action: submit_for_approval(view="...", sql="...")
  Observation: "User approved fix"

Iteration 7:
  Thought: "Update snapshot"
  Action: update_snapshot("upstream_orders")
  Observation: "Snapshot updated"

Iteration 8:
  Thought: "Task complete"
  Action: finish()
  ✅ Done!
```

---

## 📊 Example Output

```
╔═══════════════════════════════════════════════════════════════╗
║           DATA CONTRACT AGENT                                 ║
║           AI-Powered Self-Healing Pipeline                    ║
║           Powered by Gemini                                   ║
╚═══════════════════════════════════════════════════════════════╝

Starting AI Reasoning Agent...
AI will autonomously plan and execute repairs

ℹ️  Manual mode: AI will ask for approval before applying fixes

✅ Auto-discovered 2 views with their dependencies:
   - downstream_customer_orders_view depends on: [upstream_customers, upstream_orders]
   - downstream_orders_view depends on: [upstream_orders]

--- Iteration 1 ---
Thought: I need to get the list of upstream tables
Action: get_upstream_tables({})
Observation: Found 4 upstream tables: monitored_tables, schema_history, 
upstream_customers, upstream_orders

--- Iteration 5 ---
Thought: Check upstream_orders for changes
Action: detect_schema_changes({'table': 'upstream_orders'})
Observation: Found 3 changes in upstream_orders: Column 'amount' renamed to 
'order_amount'; Column 'status' added; Column 'priority' added

--- Iteration 6 ---
Thought: Find which views are affected
Action: find_impacted_views({'table': 'upstream_orders'})
Observation: Found 2 impacted views: downstream_customer_orders_view, 
downstream_orders_view

✅ Agent completed its goal!

Reasoning Agent Summary:
Total steps taken: 10
✓ 0 fixes applied
✗ 0 fixes rejected
```

---

## 🤝 Contributing

Contributions welcome! Please:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

---

## 📄 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details

---

## 🙏 Acknowledgments

- [Google Gemini](https://ai.google.dev/) - Powerful AI engine
- [PostgreSQL](https://www.postgresql.org/) - Reliable database system
- [FastAPI](https://fastapi.tiangolo.com/) - Modern web framework
- [Rich](https://rich.readthedocs.io/) - Beautiful terminal output

---

## 📞 Contact

- Issues: [GitHub Issues](https://github.com/your-repo/issues)
- Feature Requests: [GitHub Discussions](https://github.com/your-repo/discussions)

---

**Made with 🤖 AI and ❤️**


### 2. Setup

```bash
# Clone the repository
git clone <repo-url>
cd data-contract-agent

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment template and configure
```bash
# AI Reasoning Agent (manual approval)
python run_agent.py

# AI Reasoning Agent (auto-apply)
python run_agent.py --auto

# Web UI
python run_agent.py --web
```

Visit:
- Dashboard: http://localhost:8000
- SQL Editor: http://localhost:8000/sql-editor

## 📚 Documentation

- [USAGE.md](USAGE.md) - Detailed usage guide
- [ARCHITECTURE.md](ARCHITECTURE.md) - Technical architecture
- [docs/](docs/) - Additional documentation

## 🎯 How It Works

### 1. Auto-Discovery
```sql
-- Queries PostgreSQL system tables to find dependencies
SELECT view_name, depends_on_table FROM pg_depend...

Result:
✅ downstream_orders_view → [upstream_orders]
✅ customer_orders_view → [upstream_orders, upstream_customers]
```

### 2. Change Detection
```
Snapshot (saved): [id, email, amount]
Current (now):    [id, email, amount, status]
→ Detected: Column 'status' added
```

### 3. AI Reasoning
```
AI: "I should check for changes"
AI: "Found changes, find impacted views"
AI: "Test views, generate fixes"
AI: "Apply and verify"
```

### 4. Intelligent Fixes
```sql
-- AI generates:
CREATE OR REPLACE VIEW downstream_orders_view AS
SELECT id, email, amount, status
FROM upstream_orders;
```

## 💡 Example Workflow

```bash
# 1. Start with demo database
docker-compose up -d

# 2. Make a breaking change
psql -h localhost -U hack -d hackdb \
  -c "ALTER TABLE upstream_orders ADD COLUMN priority INT;"

# 3. Run AI agent
python run_agent.py

# Output:
# Iteration 1: AI detects change
# Iteration 2: AI finds 2 broken views
# Iteration 3: AI generates fixes
# Iteration 4: AI asks for approval
# Iteration 5: AI applies and verifies
# ✅ Done!
```

## 🛠️ Tech Stack

- **Python 3.10+** - Core language
- **PostgreSQL** - Database with system table introspection
- **Google Gemini** - AI model for reasoning and SQL generation
- **FastAPI** - Web UI framework
- **Rich** - Beautiful terminal output

## 📦 Project Structure

```
data-contract-agent/
├── run_agent.py              # Entry point
├── src/
│   ├── reasoning_agent.py    # ⭐ AI autonomous agent
│   ├── web.py                # Web UI + API
│   ├── metadata.py           # Dependency discovery
│   ├── schema_diff.py        # Change detection
│   ├── llm.py                # Gemini integration
│   ├── db.py                 # Database operations
│   └── config.py             # Configuration
├── templates/                # HTML templates
│   ├── dashboard.html
│   └── sql_editor.html
├── sql/
│   └── init.sql              # Demo database setup
└── docs/                     # Documentation
```

## 🤝 Contributing

Contributions welcome! Please read [ARCHITECTURE.md](ARCHITECTURE.md) first.

## 📄 License

MIT License

---

**Made with 🤖 and ❤️**

│   ├── metadata.py        # Dependency tracking
│   ├── schema_diff.py     # Schema change detection
│   └── web.py             # Web dashboard
├── sql/
│   └── init.sql           # Database initialization
├── scripts/
│   └── demo_break_schema.py  # Demo script
├── metadata/
│   └── dependencies.json  # Dependency configuration
├── templates/             # Web UI templates
├── static/                # Web UI static files
├── docker-compose.yml     # PostgreSQL container
├── requirements.txt       # Python dependencies
└── .env.example          # Environment template
```

## How It Works

1. **Schema Monitoring**: The agent compares current table schemas against stored snapshots
2. **Change Detection**: Identifies additions, removals, renames, and type changes
3. **Impact Analysis**: Uses dependency metadata to find affected downstream views
4. **View Testing**: Attempts to query each impacted view to verify if broken
5. **Fix Generation**: Sends context to LLM with view definition, changes, and error message
6. **Fix Application**: Applies the generated SQL fix (auto or manual)
7. **Verification**: Re-tests the view to confirm the fix worked

## License

MIT

