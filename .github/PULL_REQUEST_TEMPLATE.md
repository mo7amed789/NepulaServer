## What changed

<!-- A short summary of the change and the problem it solves. -->

## Why

<!-- Link the issue this closes, e.g. "Closes #123", or explain the motivation. -->

## How it was tested

<!-- Commands run, surfaces checked, screenshots for UI changes. -->

- [ ] `dotnet build .\NebulaServer.csproj`
- [ ] `node Tools\validate-web.mjs` (if `Html/` changed)
- [ ] `node Tools\test-dashboard-web.mjs` (if `Html/` changed)
- [ ] Minified assets regenerated with `Tools\minify-web.ps1` (if `Html/` changed)
- [ ] `python desktop-py\tools\smoke_pages.py .\Temp\smoke` (if `desktop-py/` changed)

## Checklist

- [ ] My change is focused and follows the surrounding code style.
- [ ] I added or updated documentation where needed.
- [ ] No secrets, cookies, private keys, or personal data are included.
- [ ] I agree that my contribution is licensed under the MIT License.
