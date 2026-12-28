# Phys Notes personal companion

Run this on the learner’s computer, not the Phys Notes web server. It is optional. Settings → Storage & compute → This browser works without installation. Browser data is private to the current browser profile and account, subject to site storage eviction. Avoid shared computers.

## Pairing

1. Install Python 3.10 or newer. Extract the companion ZIP. Copy example.json to .phys-notes.json inside your home folder. Keep only the entries you need. For a local folder no extra package is required.
2. Set origin to the exact site address, for example https://www.phys-notes.com or http://127.0.0.1:8000 for local development. Do not include a path. Use the same origin as the page where you pair. Configure providers below.
3. In the extracted directory run python bridge.py or python3 bridge.py. For another config path use python bridge.py --config /path/to/config.json. Keep the process running. Do not expose port 48738 on a network.
4. In Settings → Storage & compute paste the temporary code. Allow the browser's local network permission if requested. Use Test next to a destination, then select a workspace. If the browser blocks a local connection, browser storage and platform storage still work.
5. The companion code grants this browser tab access to every target in this configuration. Do not share it. Pair only with a trusted site. Stop the process with Ctrl+C to invalidate the code. Disconnect in Settings removes the current tab's code and this browser's destination list. Sign out clears the current tab's code. Revoke external account access through the provider as well if needed.

Example minimal configuration

    {
      "origin": "https://www.phys-notes.com",
      "targets": {
        "disk": {"type":"Local folder", "path":"~/Documents","label":"My drive"}
      }
    }

Target identifiers may contain letters, digits, underscores and dashes. Reserve "device" for the browser. Keep IDs stable. Each destination has its own independent data. Never reuse the same ID for a different account. Use one companion process per destination. Do not modify the files while the companion is writing.

## File and database providers

* Local folder writes into a PhysNotes subdirectory of the configured path. You may point this at a personal synced directory. Keep that folder private.
* Google Drive, Microsoft OneDrive, Dropbox, Amazon S3, Azure Blob Storage, self-hosted storage and university storage use the rclone CLI. Install it from https://rclone.org/downloads/ and run rclone config locally. Configure the corresponding drive, onedrive, dropbox, s3, azureblob, webdav or sftp backend. Authorize your own account. Choose a private folder, bucket or container. Set remote to an existing rclone path, e.g. drive:Study. Verify it with rclone lsjson drive:Study --stat. The test checks reachability, and selecting the storage verifies writing the index. Use read, write and delete permissions only for the intended directory.
* PostgreSQL and Supabase require python -m pip install "psycopg[binary]>=3.2,<4" in the companion environment. Use a dedicated, non-public database/schema and restricted login. Supply the PostgreSQL connection string with TLS verification in the environment variable named by dsn_env. For Supabase use the database connection string, not an anon key. The app uses the table phys_notes_objects(path text PRIMARY KEY, body bytea NOT NULL). Prefer a private schema outside any API-exposed schemas. The user must be able to create this table or have it pre-provisioned with access. A connection test writes, checks and deletes a test object.

Provider login secrets stay in your local environment or rclone configuration. Browser pairing uses a local HTTP loopback address, an exact Origin check and a temporary bearer code. This is not end-to-end encryption. All personal data is readable to the selected destination's administrators and to the trusted Phys Notes page while in use. Use encrypted storage and backups. Each account's data is stored under a random namespace. The index contains private notes, readings, graph and work data. Binary files are addressed by the keys in index.json. Back up the entire directory or database including binary files. Provider retention policies may keep deleted versions. Use the same Phys Notes account to reconnect.

## Workbooks and compute

Select a configured destination in Python Workbooks, review the code and select Send notebook copy. Each transfer creates a new .ipynb. Run it explicitly in the destination. Changes made to that copy are independent. No code runs automatically on a server.

* Jupyter and University HPC with JupyterHub use a running notebook server. Set url to its base URL, including /user/USERNAME on JupyterHub when appropriate. Set the named token_env variable with a token scoped to your server. The companion checks api/status and uploads with the Jupyter contents API. Open the returned Lab link and sign in normally. Use HTTPS except for localhost.
* Google Colab uses a configured Google Drive rclone remote, including an existing folder such as drive:Colab Notebooks. Open the resulting Colab link with the same Google account.
* University HPC with remote uses the configured SFTP provider. Files land in the specified folder. Set portal to the institution's HTTPS portal for launching a session. This does not submit batch jobs or request cluster resources.
* GitHub requires an initialized private repository and a fine-grained token limited to that repository with Contents read and write permissions. Name its environment variable with token_env. Every explicit transfer creates a separate notebook commit. GitHub history persists until removed there. No automatic synchronization.

## Switching and recovery

Only one personal storage destination is active in a browser profile at a time. The free platform workspace is retained. Switching is non-destructive and does not migrate records. Copy operations cover the latest document versions, recreate containing folders and preserve originals at the source. On return to Phys Notes, smaller files are copied first up to the platform quota. Check results before deleting any source. Course submissions, public and community records, account details, grading and credentials remain platform-managed. A personal file is limited to 256 MiB and the same transfer ceiling applies to the JSON index. Compute transfers are limited to 10 MiB. This initial connector is designed for single-user storage, not real-time multi-device editing.
