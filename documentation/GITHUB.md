# GitHub repository settings

**Repository name** `certichain`

**Description**  
Ethereum-backed academic credential registry with role-based dashboards, PDF fingerprint verification, QR lookup, bulk issuance and revocation.

**Topics**  
`ethereum` `solidity` `web3` `smart-contracts` `digital-credentials` `certificate-verification` `react` `vite` `flask` `hardhat` `qrcode`

## Publish after review

Create an empty public repository named `certichain` in your GitHub account. Leave the GitHub README, license and gitignore options unchecked so the repository starts empty. Replace `YOUR_GITHUB_USERNAME` below and run the commands from the parent of the prepared `CertiChain-GitHub` folder.

```powershell
Set-Location .\CertiChain-GitHub
git init -b main
git add --all
git diff --cached --name-status
git diff --cached --check
git status --short --ignored
git commit -m "Prepare CertiChain portfolio release"
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/certichain.git
git push -u origin main
```

Review the staged files before committing. GitHub repository visibility and access are managed in GitHub settings. Choose a license when you are ready to specify reuse terms.
