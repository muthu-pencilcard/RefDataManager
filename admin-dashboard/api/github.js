// GitHub API wrapper for creating PRs
class GitHubAPI {
    constructor(token, owner, repo) {
        this.token = token;
        this.owner = owner;
        this.repo = repo;
        this.baseURL = 'https://api.github.com';
    }

    async createPullRequest(changes, title, body) {
        try {
            // 1. Get the default branch SHA
            const mainBranch = await this.getBranch('main');

            // 2. Create a new branch
            const branchName = `refdata-update-${Date.now()}`;
            await this.createBranch(branchName, mainBranch.commit.sha);

            // 3. Update ref_data.json on the new branch
            const refDataContent = await window.storage.get('ref_data', true);
            const content = btoa(refDataContent.value); // Base64 encode

            await this.updateFile(
                'output/ref_data.json',
                content,
                `Update reference data - ${changes.length} changes`,
                branchName
            );

            // 4. Create pull request
            const pr = await fetch(`${this.baseURL}/repos/${this.owner}/${this.repo}/pulls`, {
                method: 'POST',
                headers: {
                    'Authorization': `token ${this.token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    title,
                    body,
                    head: branchName,
                    base: 'main'
                })
            });

            return await pr.json();
        } catch (error) {
            console.error('Failed to create PR:', error);
            throw error;
        }
    }

    async getBranch(branchName) {
        const response = await fetch(
            `${this.baseURL}/repos/${this.owner}/${this.repo}/branches/${branchName}`,
            {
                headers: { 'Authorization': `token ${this.token}` }
            }
        );
        return await response.json();
    }

    async createBranch(branchName, sha) {
        const response = await fetch(
            `${this.baseURL}/repos/${this.owner}/${this.repo}/git/refs`,
            {
                method: 'POST',
                headers: {
                    'Authorization': `token ${this.token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    ref: `refs/heads/${branchName}`,
                    sha
                })
            }
        );
        return await response.json();
    }

    async updateFile(path, content, message, branch) {
        // Get current file SHA if exists
        let sha = null;
        try {
            const existing = await fetch(
                `${this.baseURL}/repos/${this.owner}/${this.repo}/contents/${path}?ref=${branch}`,
                {
                    headers: { 'Authorization': `token ${this.token}` }
                }
            );
            const data = await existing.json();
            sha = data.sha;
        } catch (error) {
            // File doesn't exist, that's ok
        }

        const response = await fetch(
            `${this.baseURL}/repos/${this.owner}/${this.repo}/contents/${path}`,
            {
                method: 'PUT',
                headers: {
                    'Authorization': `token ${this.token}`,
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    message,
                    content,
                    branch,
                    ...(sha && { sha })
                })
            }
        );

        return await response.json();
    }
}

// Initialize GitHub API
window.githubAPI = new GitHubAPI(
    'YOUR_GITHUB_PAT', // Set this in config
    'your-org',
    'app1-dev-refdata'
);
