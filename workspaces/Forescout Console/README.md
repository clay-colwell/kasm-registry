
# Forescout Console Kasm workspace

Drop either of these into `workspaces/Forescout Console/console/` (the actual
folder name contains a space, not `%20`):

- A vendor installer with its original name, for example
  `Forescout-Console-setup-Linux-9.1.7-269.run`. Older names such as
  `CounterACT-Console-setup-Linux-8.5.6-126_Upgrade_from_8.3.0-233_upward.run`
  are also supported.
- A prepared `<version>.tar.gz`, for example `8.5.6.tar.gz`, containing one
  top-level folder named `Forescout Console`.

Keep **one source per Console version**. If both formats or multiple installer
builds exist for the same version, validation fails with a message to remove
one. Both formats use Git LFS because they exceed GitHub's normal file limit.
Install Git LFS before committing these files (`git lfs install`).

For `.run` inputs, the workflow runs the vendor installer with
`--mode unattended --unattendedmodeui none --prefix "/home/kasm-user/Forescout Console"`
in a disposable amd64 Debian container with networking disabled. No GUI or
manual repackaging is needed. It checks the installed version, launcher, and
bundled Java runtime, clears initial login preferences/fingerprints, and creates
an ignored `.prepared/<version>.tar.gz` for the existing Dockerfile. The original
installer is preserved; the temporary archive is not committed. Only use
trusted vendor installers, since conversion executes their code.

To convert an installer locally, including on macOS with Docker running:

```bash
python3 scripts/prepare_forescout_console.py \
  'workspaces/Forescout Console/console/Forescout-Console-setup-Linux-9.1.7-269.run'
```

The helper prints the output path. Use `--output /path/to/9.1.7.tar.gz` to create
a standalone archive elsewhere. It refuses to overwrite an existing output;
remove that generated file explicitly before rerunning. Prepared archives pass
through validation unchanged. For a manual Docker build, run this helper first
and pass `CONSOLE_ARCHIVE=.prepared/9.1.7.tar.gz` (or the original archive filename).
The Dockerfile consumes normalized archives; GitHub Actions performs conversion
automatically.

On a matching push, GitHub Actions:

1. discovers each source and validates selected build inputs and generates one registry workspace per version;
2. builds an amd64 image for each Kasm/base-image combination;
3. publishes one GHCR repository per Console version, using explicit Kasm tags
   such as `ghcr.io/clay-colwell/forescout-console-8.5.5:1.19.0-rolling-weekly`;
   and
4. commits the generated workspace metadata, which triggers the existing
   registry site deployment.

The same workflow checks the upstream rolling-weekly images every Monday at
07:00 UTC (03:00 EDT, or 02:00 EST after the winter clock change). It compares
the current base manifest digest with the digest recorded on the published
image and skips unchanged combinations.
A source-only push builds only the Console versions whose `.tar.gz` or `.run`
files changed. Changes to shared image inputs rebuild every Console version.
Workspace image sizes are estimates calculated from the Console archive's
uncompressed contents plus a calibrated per-Kasm image overhead; published
images are not downloaded again solely for size measurement.
Docker's `DISK USAGE` column includes both compressed content and unpacked
snapshot storage and should not be used directly as `uncompressed_size_mb`.

The repository must allow GitHub Actions to read/write repository contents and
packages. Make the GHCR package public if Kasm should pull it without registry
credentials; otherwise configure GHCR credentials in Kasm.

To regenerate metadata locally:

```bash
python3 scripts/generate_forescout_workspaces.py
```

After a Console updates itself from an Enterprise Manager, close the Console
and package the updated installation from inside the Kasm session with:

```bash
package-forescout-console
```

The utility cleans environment-specific and transient data, reads the updated
version, and creates `/home/kasm-user/Downloads/<version>.tar.gz` ready to add
to `console/`. Use a session without Persistent Profile whenever possible.

## Browser launches from Console and SSO

XFCE's Chromium helper and the Chromium desktop URL handlers use
`/usr/local/bin/kasm-open-browser`. This GUI-only launcher disconnects stdin,
stdout, and stderr from the caller. Some Console versions start `xdg-open`
through Java and close its process pipes before Chromium starts; the upstream
Chromium wrapper otherwise receives SIGPIPE, causing XFCE's misleading
“Failed to execute default Web Browser: Input/output error” dialog.

The standard `chromium` and `chromium-browser` commands retain their output for
terminal use. The XFCE helper keeps the `chromium` ID, so existing persistent
profiles using that helper benefit after their container image is updated.
Existing running sessions must be recreated from the updated image. Custom
per-user helper overrides may need to be reset to the Chromium helper.

For a regression check, copy `tests/browser_launch_smoke.py` into a fresh
running Kasm desktop and run it with Python 3 before opening Chromium. It
reproduces the closed-pipe launch and checks exact URL delivery using a
loopback HTTP server; no Enterprise Manager or SSO credentials are needed.

## Preload browser passwords at workspace startup

On workspace startup, after `/usr/bin/desktop_ready` confirms the desktop is
ready and before launching the Console, the image checks
`/home/kasm-default-profile/.config/forescout/browser-passwords.csv`. The root
startup hook stages it into `/home/kasm-user/.config/forescout/browser-passwords.csv`
as `kasm-user`, removes the template CSV, and makes the default-profile directory
root-owned with mode `0700`. It then runs the headless importer as `kasm-user`,
reading only the user-profile CSV. **The user-profile CSV is deleted whether
import succeeds, fails, times out, or is skipped because the profile is locked.**
If no CSV exists, import is skipped; template access is still restricted.
Users do not need to open Chromium to trigger the import. Browser launches,
including `kasm-open-browser`, do not check or import this file.

### Kasm File Mapping

In **Kasm Admin > Workspaces > Workspaces > [Forescout Console Workspace] >
File Mapping > Add File Mapping**, configure:

- Enabled: `True`
- Type: `Text`
- Name: `browser-passwords.csv`
- Description: `Preload browser login credentials at workspace startup`
- Destination Path: `/home/kasm-default-profile/.config/forescout/browser-passwords.csv`
- Executable: `False`
- Writable: `False`
- Contents (replace the example URLs and credentials):

```csv
url,username,password
https://em.example.com,admin,REPLACE_WITH_PASSWORD
https://portal.example.com,analyst,REPLACE_WITH_PASSWORD
```

No environment variable, Docker Run Config override, or Agent volume is needed.
Map to the default-profile path above. Kasm copies it into
`/home/kasm-user/.config/forescout/browser-passwords.csv` for fresh profiles.
Existing Persistent Profiles skip that copy, so the staging helper explicitly
refreshes just this CSV from the template before the directory is restricted.
The importer always reads the copy in `/home/kasm-user`, never the template.
A manually supplied CSV in the running user's path is supported as a fallback.
See [Kasm's profile mapping rules](https://docs.kasm.com/docs/how-to/workspaces-sessions/file-mappings).
The mapped file does not need to be writable: deletion depends on its parent
directory's permissions. The image precreates the template directory with the
required permissions; staging and all operations on user-profile paths run as
`kasm-user`. Do not replace the File Mapping with a read-only bind mount, which
can prevent removing the mounted file itself.

Use standard CSV quoting for values containing commas or quotes. Managed
bookmarks remain separate: the CSV URL should identify the actual login site,
including the identity provider's URL when a bookmark redirects to SSO.
Deletion removes both container copies, not the contents saved in Kasm's File
Mapping configuration; Kasm can supply another copy for a new session.

### Startup behavior and persistent profiles

The helper waits up to 45 seconds for Chromium's native import result, then
stops its headless browser and cleans up its own browser lock before the Console
starts. Browser diagnostics are kept in a temporary file and discarded; session
logs show only generic import/deletion status. Failure does not prevent Console
startup. If filesystem permissions prevent deletion, session logs report it.

The CSV is disposable even when import fails. Correct the File Mapping and
start a new session to retry. Adding a CSV after startup does not trigger an
import automatically; to consume it manually with Chromium fully closed, run
`/usr/local/bin/import-browser-passwords` inside the workspace. That command also
deletes the CSV regardless of import outcome.

Identical rows do not duplicate saved entries on the tested build; changed
passwords for the same URL and username update the saved entry. Deleting the
CSV does not remove credentials from Chromium's password manager. Entries in a
Persistent Profile remain until removed through Password Manager. Verify saved
entries there before relying on autofill; MFA and form behavior still depend on
the target website.

Rebuild/publish the image, pull the updated tag on the Agents, and create a new
session to get this startup helper. Preserve the image's
`/dockerstartup/kasm_post_run_root.sh`: it waits for desktop readiness, stages
credentials, restricts the template, runs import as `kasm-user`, and signals
`/run/forescout-startup-complete`. The custom startup script waits for this signal
before launching the Console (up to 90 seconds). If you override either startup
hook, retain this ordering. Generic Docker launches that do not invoke Kasm's
root hook will not perform these steps automatically.

Once the root hook finishes, ordinary workspace users cannot list or read
`/home/kasm-default-profile`; root access can still read it. The user's live
profile remains accessible. Resuming an existing desktop does not necessarily
rerun container startup; create a new session when changing the File Mapping.

### Verified build and regression check

Tested the helper in a network-isolated disposable container using
`ghcr.io/clay-colwell/forescout-console-9.1.7:1.19.0-rolling-weekly`
(local image ID `36448650d360`), Fedora Chromium
`157.0.8103.78-1.fc43.x86_64`. The regression checks absent files, native import
into `Login Data`, repeated imports, password updates, deletion after success,
invalid input and locked-profile skips, and browser process/lock cleanup.
The root hook was also exercised with read-only, root-owned input in both
fresh-copy and existing-profile scenarios: import used the user profile, both
CSVs were deleted, and `kasm-user` could not read the template directory.
Other Kasm tags/browser versions remain unverified; Chromium's
`--import-passwords` support is build-dependent.

With the helper installed in a disposable container, run:

```bash
python3 browser_password_import_smoke.py
```

The script is in `tests/` and uses a temporary HOME and dummy credentials.
Chromium's startup importer is described in its
[implementation history](https://chromium.googlesource.com/chromium/src.git/+/ca99885e1b71766c251e04cad68de31921f4e07e).
Manual CSV import remains available in
[Password Manager settings](https://support.google.com/chrome/answer/13068232?hl=en).

## Customizing Workspace for your Environment

To make it easier for users to use the Forescout Console in your environment, you may wish to utilize the File Mappings feature on the workspace config to update the Console launcher shortcut to autologin to your local Forescout Console instance, create a shortcut to the Web Dashboard, pre-load `local.properties` (to avoid the redundant JRE update check on login and set other preferences) and `login.fingerprint.properties` (to avoid the fingerprint prompt on initial login). 

To map these files, go to Kasm Admin > Workspaces > Workspaces > [The Forescout Console Workspace] > File Mapping > Add File Mapping. Use the following settings for each suggested file mapping below:

### forescout.desktop

This file is used to override the default Forescout Console desktop launcher shortcut with a custom one that autologins to your Forescout Console instance. This also updates the autolaunch of the Console on image creation.
- Enabled: `True`
- Type: `Text`
- Name: `forescout.desktop`
- Description: `Shortcut to open Console with credentials pre-filled`
- Destination Path: `/home/kasm-default-profile/Desktop/forescout.desktop`
- Executable: `True`
- Writable: `False`
- Contents *(Make sure to replace `USERNAME`, `PASSWORD`, and `EM_IP` with your actual credentials and Console IP address)*:
```
[Desktop Entry]
Version=1.0
Type=Application
Terminal=false
Exec=/home/kasm-user/Forescout\ Console/GuiManager/current/Forescout\ Console --user USERNAME --password PASSWORD --host EM_IP
Name=Console
Icon=/home/kasm-user/Forescout Console/GuiManager/current/etc/images/mainwindows/System_Icon_Big.png
Comment=
Path=
StartupNotify=false
```

### webdashboard.desktop

This file is used to create a shortcut on the desktop to go to the Forescout Web Dashboard.
- Enabled: `True`
- Type: `Text`
- Name: `webdashboard.desktop`
- Description: `Shortcut to Forescout Web Dashboard`
- Destination Path: `/home/kasm-default-profile/Desktop/webdashboard.desktop`
- Executable: `True`
- Writable: `False`
- Contents *(Make sure to replace `EM_IP` with your actual Console IP address)*:
```
[Desktop Entry]
Version=1.0
Name=Web Dashboard
GenericName=Web Browser
Comment=Access the Internet
Exec=chromium-browser "https://EM_IP"
Terminal=false
X-MultipleArgs=false
Type=Application
Icon=/home/kasm-user/Forescout Console/GuiManager/current/etc/images/toolbar/ConfigureOver.png
Categories=Network;WebBrowser;
MimeType=text/html;text/xml;application/xhtml+xml;x-scheme-handler/http;x-scheme-handler/https;
StartupWMClass=chromium-browser
StartupNotify=true
```

### bookmarks.json (Chromium managed bookmarks)

Use a Chromium policy file to show a shared bookmarks folder and keep the
bookmarks bar visible. Add a File Mapping with these settings:

- Enabled: `True`
- Type: `Text`
- Name: `bookmarks.json`
- Description: `Managed browser bookmarks`
- Destination Path: `/etc/chromium/policies/managed/bookmarks.json`
- Executable: `False`
- Writable: `False`
- Contents (replace the example names and URLs with your environment's links):

```json
{
  "BookmarkBarEnabled": true,
  "ManagedBookmarks": [
    {
      "toplevel_name": "Lab Resources"
    },
    {
      "name": "Email",
      "url": "https://mail.example.com/"
    },
    {
      "name": "Forescout Dashboard",
      "url": "https://forescout.example.com/"
    },
    {
      "name": "Certificate Authority",
      "url": "https://ca.example.com/certsrv/"
    }
  ]
}
```

For this image's Fedora Chromium build, the directory is
`/etc/chromium/policies/managed/`, **not**
`/etc/opt/chromium/policies/managed/`. Map this system policy directly into
`/etc`; it does not belong under either Kasm profile directory and does not
depend on the default-profile copy. Keep Kasm's existing
`default_managed_policy.json` file; the separate `bookmarks.json` adds these
policies without replacing it.

Save the mapping, delete the old Kasm session, and create a new one so Kasm
injects the file. In Chromium, open `chrome://policy`, select **Reload policies**,
and confirm that `ManagedBookmarks` and `BookmarkBarEnabled` appear with no
errors. The bookmarks bar should contain a **Lab Resources** folder. Changing
`toplevel_name` changes that folder's label.

If the policies are missing, check inside the running workspace that
`/etc/chromium/policies/managed/bookmarks.json` exists and is readable. Reloading
policies does not apply a changed Kasm File Mapping to an existing session.
If Chromium reports a policy error, check the JSON syntax and ensure the
bookmark array is inside the `ManagedBookmarks` property, as shown above.

Managed bookmarks supply links only. To preload login credentials separately,
see [Preload browser passwords at workspace startup](#preload-browser-passwords-at-workspace-startup).
See also Chromium's [Linux policy setup](https://www.chromium.org/administrators/linux-quick-start/)
and the [ManagedBookmarks policy reference](https://chromeenterprise.google/policies/managed-bookmarks/).

### local.properties

This file is used the console for various preferences, to avoid the redundant JRE update check on login. Pre-fill with your preferences so the console feels at home, even on a fresh Kasm instance.
- Enabled: `True`
- Type: `Text`
- Name: `local.properties`
- Description: `Customized local.properties`
- Destination Path: `/home/kasm-default-profile/Forescout Console/GuiManager/current/etc/local.properties`
- Executable: `False`
- Writable: `False`
- Contents *(It is recommend to copy the contents from a real console `local.properties` after you use it and login to a real instance and do whatever customizations you want -- policy column customizations, file browser paths, etc.)*:
```
#Site properties.
#Sun Jul 05 12:29:23 EDT 2026
login.parameters.type.method=STANDARD
screen.max=true
fs.java.version.home=jre1.8.0_442-3
```

### login.fingerprint.properties

This file is used by the console to remember what EMs it has already connected to. Pre-fill with your actualy EM Fingerprint to stop the "Do you trust this server" dialog when connecting to your EM with a fresh Kasm instance.
- Enabled: `True`
- Type: `Text`
- Name: `login.fingerprint.properties`
- Description: `Automatically trust Forescout instance Fingerprint`
- Destination Path: `/home/kasm-default-profile/Forescout Console/GuiManager/current/etc/login.fingerprint.properties`
- Executable: `False`
- Writable: `False`
- Contents *(Copy the contents from a real console `login.fingerprint.properties` after you login to your Forescout EM and save the Fingerprint)*:
```
#Sun Jul 05 12:29:01 EDT 2026
192.168.1.100=123ABC321
```
