# Ref Data Manager Setup

## Prerequisites
- Python 3.11+
- Node.js (for dashboard development)
- AWS CLI configured
- GitHub Account and PAT

## Installation

1. Install Python dependencies:
   ```bash
   cd tools
   pip install -r requirements.txt
   ```

2. Configure Amplify:
   - Copy `amplify_outputs.dart` from your backend project to `config/amplify_outputs.dart`.
   - Run config extraction:
     ```bash
     ./scripts/extract-config.sh
     ```

## Usage

### Generating Data
Run the generator tool:
```bash
cd tools
python enhanced_prompt_multilang.py
```

### Admin Dashboard
Open `admin-dashboard/index.html` in your browser.
Note: For full functionality (GitHub API), you may need to serve it via a local server:
```bash
npx serve admin-dashboard
```

## Deployment
Push changes to `main` to trigger production deployment.
