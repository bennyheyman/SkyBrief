# Launching SkyBrief (free)

## 1. Permissions and courtesy

SkyBrief is free, so VATSIM's rule against commercial use that involves payment doesn't apply. It's still worth a friendly heads-up:

| Service | What to do |
|---|---|
| **VATSIM** | Optional: email VATSIM through vatsim.net to say SkyBrief reads the public data feed and works alongside vPilot (it never connects to the network). Don't use VATSIM's logo or name as if you're affiliated. |
| **SimBrief / Navigraph** | Optional: post in the SimBrief API forum so they know SkyBrief fetches users' latest OFP. |
| **Hoppie's ACARS** | Email hoppie@hoppie.nl as a courtesy. SkyBrief already polls every 45–75 seconds, as Hoppie asks. |
| **Aircraft developers** | "Works with the Global 6000" is fine; don't use their logos. |

## 2. Accounts (all free except the domain)

1. **GitHub**: store the code and host app downloads as releases.
2. **Cloudflare**: runs the website and the free account features. Buy your domain through Cloudflare Registrar (about $10–15 a year).
3. **Google Cloud** (optional): only for "Sign in with Google".
4. **Discord**: see `docs/DISCORD.md`.

You don't need Anthropic or OpenAI accounts for anyone else: each pilot adds their own keys in SkyBrief.

## 3. Put the website online (about 20 minutes)

Follow `cloud/README.md`. Then set `DEFAULT_CLOUD` in `account.py` to your domain.

## 4. Release a version

1. Put the code on GitHub (a public or private repo). The workflows in `.github/workflows` start working on their own.
2. One time only: compile the toolbar button with the MSFS 2024 SDK (`python msfs_setup.py build-panel`) and commit the `.spb` file.
   Without it, releases still include the EFB app; only the toolbar button is missing.
3. Set `VERSION` in `account.py` and write the notes in `CHANGELOG.md`.
4. Tag it: `git tag v0.6.0` then `git push --tags`. GitHub runs the tests, builds `SkyBrief-Setup-0.6.0.exe`, and publishes the release with checksums.
5. Open the finished run on GitHub's **Actions** tab: its summary shows the lines to paste into `cloud/wrangler.toml`. Paste them, then run `npm run deploy` in `cloud`.
   Every installed SkyBrief updates itself the next time it starts.
6. Post in `#announcements` and `#changelog` on Discord.

**SmartScreen:** new unsigned apps show a "Windows protected your PC" warning until they build reputation. The setup page tells people
to click More info → Run anyway. To remove the warning, you can buy a code-signing certificate later (roughly $100–300 a year) and sign
the installer in the release workflow.

## 5. Running costs

| Item | Cost |
|---|---|
| Domain | About $10–15 a year |
| Cloudflare Workers + D1 | $0 on the free plan; $5/month if you outgrow it |
| AI | $0 to you: pilots use their own keys |

Optional: add a "Buy me a coffee" or Ko-fi link to the website footer to help cover the domain.
