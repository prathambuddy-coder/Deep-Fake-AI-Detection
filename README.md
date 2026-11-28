# Deepfake AI Detection System

A file authenticity verification and deepfake propagation tracking system
built using three core **Discrete Mathematics** concepts:

1. **Propositional Logic** — Metadata validation with truth-value propositions
2. **Modular Arithmetic** — SHA-256 cryptographic hashing for integrity checks
3. **Graph Theory** — Directed graph analysis for propagation tracking

---

## System Architecture & Workflow

```
┌─────────┐   ┌──────────────┐   ┌──────────────┐   ┌──────────────┐
│  Start  │──▶│ Upload Image │──▶│  Metadata    │──▶│ Generate     │
│         │   │   / File     │   │  Validation  │   │ SHA-256 Hash │
└─────────┘   └──────────────┘   └──────────────┘   └──────────────┘
                                  Propositional       Modular
                                  Logic (P∧Q∧R)       Arithmetic
                                        │                   │
                                        ▼                   ▼
                                 ┌──────────────┐   ┌──────────────┐
                                 │  Compare w/  │◀──│   Hash       │
                                 │ Original Hash│   │  Generated   │
                                 └──────┬───────┘   └──────────────┘
                                        │
                               ┌────────┴────────┐
                               ▼                  ▼
                        ┌─────────────┐    ┌─────────────┐
                        │  TAMPERED   │    │  AUTHENTIC  │
                        └─────────────┘    └──────┬──────┘
                                                  │
                                                  ▼
                                 ┌──────────────────────────┐
                                 │  Sharing Graph Analysis  │
                                 │  (Graph Theory / BFS)    │
                                 └────────────┬─────────────┘
                                              │
                                              ▼
                                 ┌──────────────────────────┐
                                 │  Identify Patient Zero   │
                                 │  & Generate Report       │
                                 └──────────────────────────┘
```

---

## Project Structure

```
Deepfake_Detection/
├── main.py                      # Master pipeline orchestrator
├── requirements.txt             # Python dependencies
├── README.md                    # This file
├── data/
│   ├── sharing_network.csv      # File-sharing network data
│   ├── metadata_test_data.csv   # Test cases for metadata rules
│   └── hash_store.json          # Registered file hashes (original baselines)
├── modules/
│   ├── logic/                   # Stage 2: Propositional Logic (Yash)
│   │   ├── metadata.py          # File metadata extraction
│   │   ├── rules.py             # P ∧ Q ∧ R rule evaluation
│   │   └── test_logic.py        # Unit tests
│   ├── hashing/                 # Stage 3-5: Modular Arithmetic
│   │   ├── hash_generator.py    # SHA-256 hash computation
│   │   ├── hash_comparator.py   # Hash store & comparison
│   │   └── test_hashing.py      # Unit tests
│   ├── graph/                   # Stage 6-7: Graph Theory
│   │   ├── graph_analysis.py    # Directed graph & Patient Zero
│   │   ├── visualization.py     # Network visualization
│   │   └── test_graph.py        # Unit tests
│   └── report/                  # Stage 8-9: Report Generation
│       └── report_generator.py  # Final authenticity report
├── docs/
│   ├── logic_propositional_logic.md
│   ├── hashing_modular_arithmetic.md
│   └── graph_theory_propagation.md
└── outputs/                     # Generated reports & graphs
```

---

## Setup

### Prerequisites
- Python 3.9 or higher (Python 3.11 recommended for Docker/PaaS)

### Installation

```bash
pip install -r requirements.txt
```

### Run Web Interface

**Development:**
```bash
python app.py
# Open http://localhost:5000
```

**Production (Linux / Docker / Render / Railway):**
```bash
cp .env.example .env   # set SECRET_KEY
gunicorn -c gunicorn_config.py app:app
```

**Production (Windows):**
```bash
waitress-serve --host=0.0.0.0 --port=5000 app:app
```

**Docker:**
```bash
docker build -t deepfake-detector .
docker run -p 8000:8000 -e SECRET_KEY="your-secret-key" deepfake-detector
```

---

## Usage

### 1. Register an Original File
Before checking files, register the known-good originals:

```bash
python main.py register path/to/original_image.jpg
```

This computes the SHA-256 hash and stores it in `data/hash_store.json`.

### 2. Check a File for Tampering

```bash
python main.py check path/to/suspicious_image.jpg
```

This runs the complete pipeline:
- Metadata validation (propositional logic)
- SHA-256 hash comparison (modular arithmetic)
- Sharing network analysis (graph theory)
- Generates a report in `outputs/`

### 3. Analyze Sharing Network Only

```bash
python main.py graph                          # Uses default sharing_network.csv
python main.py graph path/to/custom_data.csv  # Uses custom CSV
```

### 4. Run Demo

```bash
python main.py demo
```

Runs an automated demonstration that:
1. Creates a sample file
2. Registers it as original
3. Checks it (→ Authentic)
4. Tampers with it
5. Checks again (→ Tampered)

---

## Discrete Mathematics Concepts

### 1. Propositional Logic (Module: `logic/`)

Three propositions about each uploaded file:

| Symbol | Proposition                     | Function              |
|--------|---------------------------------|-----------------------|
| P      | File type is valid              | `check_file_type()`   |
| Q      | File size is within limits      | `check_file_size()`   |
| R      | Metadata is available           | `check_metadata()`    |

**Decision Rule**: `P ∧ Q ∧ R → PASS` | `¬P ∨ ¬Q ∨ ¬R → FLAG`

This applies **De Morgan's Law**: `¬(P ∧ Q ∧ R) ≡ ¬P ∨ ¬Q ∨ ¬R`

### 2. Modular Arithmetic (Module: `hashing/`)

SHA-256 uses arithmetic modulo 2³² in its compression function:
- 64 rounds of additions mod 2³²
- Bitwise operations: AND, OR, XOR, NOT, ROTR, SHR
- Produces a deterministic 256-bit (64 hex char) digest

**Property**: Even a 1-bit change produces a completely different hash
(avalanche effect), making it ideal for tamper detection.

### 3. Graph Theory (Module: `graph/`)

Models the file-sharing network as a directed graph G = (V, E):
- **Vertices (V)**: Users in the network
- **Edges (E)**: File-sharing events (sender → receiver)
- **In-degree**: Number of times a user received the file
- **Out-degree**: Number of times a user shared the file
- **Patient Zero**: Source node with in_degree = 0, out_degree > 0

BFS traversal traces propagation paths from Patient Zero to all recipients.

---

## Running Tests

```bash
# All tests
python -m pytest modules/ -v

# Individual modules
python -m pytest modules/logic/test_logic.py -v
python -m pytest modules/hashing/test_hashing.py -v
python -m pytest modules/graph/test_graph.py -v

# Without pytest
python -m modules.logic.test_logic
python -m modules.hashing.test_hashing
python -m modules.graph.test_graph
```

---

## Team

| Member | Module            | Discrete Math Concept |
|--------|-------------------|-----------------------|
| Yash   | Logic / Metadata  | Propositional Logic   |
| —      | Hashing           | Modular Arithmetic    |
| —      | Graph Analysis    | Graph Theory          |

---

## Output Examples

### Verdict Types

| Verdict      | Meaning                                        |
|--------------|------------------------------------------------|
| AUTHENTIC    | Logic PASS + Hash matches original             |
| TAMPERED     | Logic PASS + Hash does NOT match original      |
| SUSPICIOUS   | Logic FLAG (failed metadata validation)        |
| UNVERIFIED   | Logic PASS but no original hash registered     |
