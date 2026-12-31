# Run yayyyyy on Arch Linux or Windows

Start with the local demo to explore the menu, quote an order and run tests.
It uses Python 3.11+ and the standard library. No API, database server, browser
or payment account is required. For real documents, skip to [ERPNext](#erpnext).

Use the **erp-reliability** branch. If you downloaded the ZIP, extract it and
open a terminal in the directory containing `demo.py`. Skip the GitHub login
and clone steps. All examples use the repository root unless stated otherwise.

## Arch Linux with Wayland

On Omarchy or Hyprland, use a normal terminal. These programs run entirely
in the terminal. Leave Wayland, DISPLAY and graphics driver settings unchanged.

Install the tools if missing. The first command also upgrades your Arch system.

```bash
sudo pacman -Syu --needed python git github-cli
```

Clone the private repository with an authorized GitHub account.

```bash
cd "$HOME"
gh auth login --web --git-protocol https
gh auth setup-git
git clone --branch erp-reliability https://github.com/BabuRaoGanpat69/yayyyyy.git
cd yayyyyy
```

Run from the repository root. No virtual environment activation is required.

```bash
python --version
python -m venv --without-pip .venv
.venv/bin/python demo.py --menu
.venv/bin/python demo.py
.venv/bin/python demo.py --tea 6 --discount 10
.venv/bin/python -m unittest discover -v
```

To run again in a new terminal, use `cd ~/yayyyyy` and then
`.venv/bin/python demo.py`. Change the path if you extracted the ZIP elsewhere.

## Windows PowerShell

Install any missing tools using WinGet. Reopen PowerShell after installation.

```powershell
winget install --exact --id Python.Python.3.14
winget install --exact --id Git.Git
winget install --exact --id GitHub.cli
```

Clone using your GitHub account. If you are using the ZIP, open the extracted
project directory in PowerShell instead.

```powershell
Set-Location $HOME
gh auth login --web --git-protocol https
gh auth setup-git
git clone --branch erp-reliability https://github.com/BabuRaoGanpat69/yayyyyy.git
Set-Location yayyyyy
```

Use the virtual environment executable directly. This avoids changing the
PowerShell execution policy. If you already have another Python 3.11+ release,
replace `py -3.14` with its interpreter command.

```powershell
py -3.14 --version
py -3.14 -m venv --without-pip .venv
.\.venv\Scripts\python.exe demo.py --menu
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe demo.py --tea 6 --discount 10
.\.venv\Scripts\python.exe -m unittest discover -v
```

On later runs, use `Set-Location "$HOME\yayyyyy"` and then
`.\.venv\Scripts\python.exe demo.py`.

## Operating the demo

| Command arguments | Expected behavior |
|---|---|
| `demo.py --help` | List the available flags. |
| `demo.py --menu` | Show price tiers in [restaurant.json](restaurant.json). |
| `demo.py` | Three teas, two cake slices and a sandwich total INR 600.00 before tax. |
| `demo.py --tea 6 --discount 10` | Six teas qualify for INR 80 each. After the discount the basket totals INR 702.00. |

To change the sample basket, edit the `cart` object in `restaurant.json`. Use
existing item codes and positive quantities. A quote creates no order, ledger
entry or payment. Each command exits on completion. Press Ctrl+C to interrupt.

## Benchmarks and optional source checks

Run from the same project root. Benchmarks use temporary SQLite databases.
Set ERPNEXT_ROOT only for a trusted extracted source tree containing the
`erpnext` package. The optional tests execute selected source methods.

**Arch Linux**

```bash
.venv/bin/python benchmark.py --requests 2000 --workers 24
.venv/bin/python profile_engines.py
# Optional, adjust the path to your extracted source
ERPNEXT_ROOT="$HOME/erpnext-develop" .venv/bin/python -m unittest -v test_source
```

**Windows PowerShell**

```powershell
.\.venv\Scripts\python.exe benchmark.py --requests 2000 --workers 24
.\.venv\Scripts\python.exe profile_engines.py
# Optional, adjust the path to your extracted source
$env:ERPNEXT_ROOT = "$HOME\erpnext-develop"
.\.venv\Scripts\python.exe -m unittest -v test_source
Remove-Item Env:ERPNEXT_ROOT
```

The default test run skips two ERPNext source checks and two server database
checks. [CI](.github/workflows/tests.yml) provisions disposable MariaDB and
PostgreSQL services. Do not point the server tests at a real site.

## ERPNext

The supplied ERPNext 17 development tree requires Python 3.14+ and matching
Frappe 17. For Windows use Ubuntu under WSL 2. On Arch use a compatible
existing Bench or a Debian/Ubuntu VM. Frappe documents [supported environments
and prerequisites](https://docs.frappe.io/framework/user/en/installation).

For a new Windows WSL installation, run this in Administrator PowerShell and
restart if prompted. Then launch Ubuntu and complete Linux user setup.

```powershell
wsl --install -d Ubuntu-24.04
```

```powershell
wsl --list --verbose
wsl -d Ubuntu-24.04
```

Run the following commands **in Linux**, including inside WSL. Keep the project
under the Linux home directory. For example, copy the Windows checkout into
Linux using the command below after substituting your Windows username.

```bash
# Only for WSL if ~/yayyyyy does not already exist
mkdir -p "$HOME/yayyyyy"
cp -r "/mnt/c/Users/YOUR_WINDOWS_USER/yayyyyy/." "$HOME/yayyyyy/"
```

### Create a development site if needed

Skip this section if you have a compatible site. First install the dependencies
and Bench CLI from the Frappe guide above. You need the database service running,
database administrator access, Node, Redis, Python 3.14 and uv. These example
commands track moving development branches. Check that both still target 17
before continuing. Prefer the matching source revisions from your own deployment.

```bash
cd "$HOME"
bench init --frappe-branch develop --python "$(uv python find 3.14)" frappe-bench
cd frappe-bench
bench get-app --branch develop https://github.com/frappe/erpnext
bench version
```

If the installed versions match, create a disposable site. Enter credentials at
the prompts. Do not put passwords in the commands.

```bash
bench new-site cafe.localhost
bench --site cafe.localhost install-app erpnext
bench use cafe.localhost
```

### Install the library and start development services

Use the actual bench path and site name on an existing installation. Install
the library in Bench's Python environment. Only ERPNext is a Frappe app here.

```bash
cd "$HOME/frappe-bench"
env/bin/python --version
uv pip install --python env/bin/python -e "$HOME/yayyyyy"
env/bin/python -c "import engines; print(engines.__file__)"
bench --site cafe.localhost list-apps
bench start
```

Leave this terminal open. Open [the development site](http://cafe.localhost:8000)
and finish ERPNext setup if prompted. Use a second Linux terminal for site
commands. Back up the site before creating tables or upgrading the queue index.

```bash
cd "$HOME/frappe-bench"
bench --site cafe.localhost backup
bench --site cafe.localhost console
```

In the Bench Python console as a System Manager, run the setup once per site
and again when upgrading the queue index. These commands change the site schema.

```python
import frappe
from engines.frappe_store import install
install()
frappe.db.commit()
from engines import catalog
print(catalog.browse(limit=5))
exit()
```

An empty list is expected if the site has no saleable items. Before submitting
real orders, read the [API contract](docs/api.md) and [database guide](docs/database.md).
The durable outbox requires a separately scheduled publisher. Use Ctrl+C in the
first terminal to stop development services. Restart with `bench start` from
the bench directory. The local demo remains independent of this site.

## Updating a Git checkout

In the repository directory, check for unsaved edits before switching branches.
These commands work in Bash and PowerShell.

```text
git status --short
git fetch origin
git switch erp-reliability
git pull --ff-only
```

If Python changes after a system upgrade, recreate the local virtual environment.
For private repository errors, check `gh auth status` and repository access.
For `No module named frappe`, use the Bench console for site operations.
