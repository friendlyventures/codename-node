# Move an existing home to Pepper

For an assisted migration, point your agent to [CODEX.md](CODEX.md). Use these commands as the operator reference.

You can move one home at a time. Everyone with an account on your node can choose when to start. Contacts and group members hosted elsewhere can stay on their current nodes. You don’t need to arrange a shared outage or exchange account lists.

There are two steps. A normal Codename update lets people start using Pepper. Later, when every active account on your home is ready, you switch your node during a short local maintenance window. **Never point a Pepper image at the original Codename volume.**

## 1. Offer the move with a normal update

Use your original Compose project, directory, configuration and volume. Keep private setup bindings, network settings and any custom mounts. Record the running node ID, active accounts, image digest and mounts privately. Check your backup and restore procedure before upgrading. If you use the [older pilot override](#existing-pilots), use `/usr/local/lib/codename/codename-node` in place of `codename-node` in the command below to avoid running an older launcher slot.

```sh
docker compose exec -T node curl -fsS http://127.0.0.1:8781/healthz
docker compose exec -T node codename-node people --data /data
docker inspect --format '{{.Image}} {{json .Mounts}}' "$(docker compose ps -q node)"
```

Install **Codename Node 0.68.0** or a compatible successor via **Manage node → Updates** or **Settings → Account & node → Node updates**. For a managed 0.66.0 or 0.67.0 launcher with automatic updates enabled you can wait for the normal installation window. Earlier versions, fixed binaries and incompatible launchers need a [host upgrade](README.md#when-the-app-cant-update-the-node). Change old image pins explicitly.

Wait for the health check to complete, then verify the version, unchanged node ID, accounts, admin access and chats. A trial can display the new version before it enables enrollment. Once people start enrolling, keep the complete archive and a compatible launcher and binary together. Older software may no longer be able to open the data.

The standard Compose file needs no edits. Leave `CODENAME_PEPPER_MIGRATION` unset. This offers the move to existing accounts without changing your registration or automatic update preferences. New accounts created on Codename during enrollment also need to move.

### What people see

1. Update Codename and connect to the node. Older apps ignore the optional offer. Choose **Not now** to keep chatting for this launch and return through **Settings → Move to Pepper**. If you can’t yet install [Pepper](https://peppermessenger.com/download) with your tester account, wait here.
2. Install Pepper alongside Codename. For Android, join Pepper’s separate Play test with the invited account. On iPhone, confirm that TestFlight actually offers Pepper. Return to Codename on one device. Confirm the Codename passkey and save a new passkey for `peppermessenger.com`. Choose **Open Pepper** and sign in with the new passkey within 24 hours. Stay signed in to Codename on this device until Pepper shows your chats. If you cancel, retry in Pepper while the registration is valid. If it expires, check status in Codename and restart setup.
3. If opening Pepper fails, use the private setup page’s Pepper sign-in QR or copy its sign-in link. A guest uses the same public **home** ID as the owner. Keep invitation links separate from sign-in links.
4. Quit and reopen Pepper. Verify the original chats, groups, media and pins. Link or sign in on every device you use. After the first successful sign-in, look for **Open Pepper** in Codename Settings. Keep both apps installed until you’ve confirmed access. Local drafts and unsent messages don’t move.
5. Review notification preferences on each device. Keep alerts off if that’s your choice. Otherwise check preview privacy, receive a background alert and open the intended conversation. Once Pepper alerts work, disable Codename alerts on that device to avoid duplicates.

Existing contacts can keep chatting across homes. For new connections, both people should open contact links in the same app. Don’t rewrite a link. On this bridge, Pepper supports existing accounts. New Pepper guest accounts can join after conversion.

### Existing pilots

The old [Compose override](compose.pepper.yaml) pins Codename 0.67.0, starts the bundled binary directly and pauses in-app updates. It also closes registration. Keep it only for an intentional pilot. Do not apply it to a newer deployment.

To leave that pilot, take a [stopped backup](#protect-a-stopped-copy). Check for older launcher slots and pending updates. Never delete the update journal or lower the archive version manually.

**Removing the override alone drops its identity pin and can reopen registration.** Keep the original project name, volume, networking and private bindings. For the stock base file, keep `BRIDGE_HOME_ID` set to the original public Node ID. Merge the following settings into `compose.override.yaml` alongside `compose.yaml`. Preserve any custom settings. Remove the old pilot file from the deployment command, including any `COMPOSE_FILE` list. If using explicit `-f` options, include the new override every time.

```yaml
services:
  node:
    image: ghcr.io/friendlyventures/codename-node:0.68.0
    stop_grace_period: 45s
    environment:
      CODENAME_EXPECTED_NODE_ID: "${BRIDGE_HOME_ID:?Set the original Node ID}"
      CODENAME_ALLOW_REGISTRATION: "false"
```

Privately inspect `docker compose config` before starting. It may contain secrets. Verify the image, original volume and ID, closed registration, default launcher and absence of the pilot’s direct entrypoint and command. For optional enrollment leave `CODENAME_PEPPER_MIGRATION` entirely absent. Stop on any mismatch. Follow the [Compose upgrade](README.md#update) and check the running configuration before resuming traffic.

For custom deployments, the running container’s `CODENAME_PEPPER_MIGRATION` determines access.

| Value | Behavior |
| --- | --- |
| Variable absent | Automatic, dismissible offer on updated apps |
| `off` | Suspend enrollment and Pepper access, retaining existing records |
| `account:<id>` | Explicit handoff only for the exact lowercase account ID from `people` |
| `1` | Explicit handoff for every eligible account |

Explicit handoffs can block normal Codename navigation. Verify access to Pepper first. Changing the selected account withdraws the previous account’s Pepper access. An empty or invalid value closes access. The 0.68.0 release includes the official Pepper Play signing origins. A custom `CODENAME_PEPPER_ANDROID_ORIGINS` replaces the entire Android list. Never add debug or upload certificates.

## 2. Check this home’s readiness

Save [pepper-status.py](pepper-status.py) alongside your Compose file. Count active accounts from your local roster, including the owner and any guests added since the update. Exclude retired accounts. Replace `3` with that number. For the running public Compose service, run the following on its Docker host.

```sh
docker run --rm -i --network none --read-only \
  --volumes-from "$(docker compose ps -q node):ro" \
  python:3.12-alpine python -B - /data 3 < pepper-status.py
```

Alternatively, use Python 3.10+ on a **stopped, checkpointed copy** with `python3 pepper-status.py /private/stopped 3`. Never delete SQLite sidecars. The live command mounts the archive read-only and reads committed WAL entries. Each account is sampled separately, so repeat the check on the frozen snapshot.

Keep the aggregate report local. Exit 0 means the expected active count matched, every active account had a confirmed Pepper sign-in and a registered Pepper device, and no unresolved contact requests remained. Exit 1 means hold. Exit 2 means the tool could not verify the archive. Treat any failure or missing report as a stop. Push routes are optional and counted separately.

**A passing report never authorizes cutover.** Device records cannot establish that a user still controls a passkey, every device has moved, or push delivery works. Verify these separately with each person. Review the following counts even on exit 0.

- Accounts with only old push routes may lose alerts. Accounts with both routes may get duplicate alerts. These are account-level hints. They cannot distinguish devices or establish a user’s preference.
- Review saved message rows, group jobs, unexpired bot events and push jobs. Drain pending work or verify that it can retry safely. Some saved rows can represent cancelled bot messages. Never delete rows to clear a count.

## 3. Switch this home

Select **Pepper Node 0.68.0** or a compatible successor. It can exchange messages with Codename peers while your contacts migrate independently. Prepare the target image, matching Pepper workers and the converter below before interrupting service. Rehearse the procedure in isolation. Allow time for a full copy and verification of all media.

### Protect a stopped copy

Use a fresh, empty directory (0700) on encrypted storage outside both projects. **Replace `/private` throughout** with its absolute path. These examples assume a POSIX shell on the Docker host, a non-root account with Docker access, Python 3.10+, tar, and the standard Compose service and named volume. Use a single shell, fresh filenames and stop immediately on any failure. Pre-pull the offline tool and matching Pepper image. Prepare a fresh destination Compose project as described below.

Pause automatic updates and new registrations. Finish pending installs or rollbacks, pause traffic, drain deliveries and bot work, then stop bot workers. Before stopping the original node, save its active roster directly from the trusted running service. Compare the IDs and roles with your independent records. Keep this file and the receipts separate from the data you move.

```sh
set -eu
umask 077
export COPYFILE_DISABLE=1
docker compose exec -T node codename-node people --data /data > /private/people.tsv
docker compose stop -t 45 node
docker compose ps -a node
```

Verify a clean stop. Keep all writers and automatic restarts disabled. Back up **all** of `/data`, including hidden files, keys, member directories, media, SQLite sidecars and launcher slots. Preserve worker state, deployment files and credentials separately.

```sh
docker compose cp -a node:/data/. - > /private/original.tar
mkdir -m 700 /private/frozen
tar -xpf /private/original.tar -C /private/frozen
test -s /private/frozen/node.sqlite
test -s /private/frozen/bots.sqlite
```

Verify restoration in isolation. Protect the original tar and configuration together and keep another encrypted copy off the host. Keep the original stopped volume untouched. On macOS, keep `COPYFILE_DISABLE=1` set for the entire procedure so tar doesn’t insert AppleDouble files into the archive. Never delete unexpected files to force a pass. Investigate their origin and retry with a clean copy.

### Verify an offline conversion

Use a trusted, stopped, checkpointed snapshot from that shutdown as `/private/frozen`. If the backup contains SQLite sidecars, recover and checkpoint the extracted copy with SQLite first. Never delete sidecars manually. Verify identity and generation against your records. Repeat the enrollment check on the frozen copy. If anyone is missing, resume service on the original node and wait.

The Linux AMD64 and ARM64 image below runs offline. Pull it before maintenance. Use an unprivileged host user who owns the private working copies (0700 directories). Adjust container IDs if Docker remaps users. Allow room for both copies, conversion output, backup and journals. This image never starts the node.

```sh
set -eu
umask 077
image='ghcr.io/friendlyventures/codename-node@sha256:9da226a605cda253fa9ade1ce277e9cdfee173df98d5240a4741a44a49b8249d'
docker pull "$image"
offline() {
  docker run --rm -i --pull=never --read-only --network none --cap-drop ALL \
    --security-opt no-new-privileges:true --user "$archive_user" \
    --tmpfs /tmp:rw,nosuid,noexec,nodev,size=128m "$@"
}
archive_user="$(id -u):$(id -g)"
offline "$image" --self-test
expected=3  # Replace with the confirmed number of active accounts.
python3 pepper-status.py /private/frozen "$expected"
offline --mount type=bind,src=/private/frozen,dst=/snapshot,readonly \
  "$image" --freeze "$expected" < /private/people.tsv > /private/freeze.json
mkdir -m 700 /private/stopped /private/converted /private/backup
cp -a /private/frozen/. /private/stopped/
offline --mount type=bind,src=/private/stopped,dst=/snapshot,readonly \
  --mount type=bind,src=/private/converted,dst=/output \
  "$image" --convert "$expected" < /private/freeze.json > /private/receipt.json
COPYFILE_DISABLE=1 tar -cf /private/backup/pepper-node.tar -C /private/converted/pepper .
```

Freeze checks active identities and roles against the original roster and records the full tree and roster including retirees. Conversion requires the same frozen contents. It checks enrollment, devices, media and history before writing a new Pepper archive. Protect the receipts independently from the archive. Never regenerate the original roster or freeze receipt from an untrusted copy to resolve a mismatch.

### Restore once into an empty volume

Use a new destination directory and the [full Pepper Compose file](https://github.com/friendlyventures/pepper-node/blob/main/compose.yaml). As in the [Pepper restore procedure](https://github.com/friendlyventures/pepper-node#moving-an-existing-archive), set a unique `COMPOSE_PROJECT_NAME` in a private `.env`, `PEPPER_NODE_VERSION=0.68.0` (or a verified compatible release), `PEPPER_EXPECTED_NODE_ID` to the original 64-character Node ID and `PEPPER_ALLOW_REGISTRATION=false`. Preserve private bindings and custom network settings. Check the effective image, ID, project name and empty destination volume. Transfer the tar and protected receipt separately and securely if the target is on another host.

Run this extraction once from the **destination Compose directory**. If you already completed the Pepper guide through extraction, skip directly to [verification](#check-the-actual-restored-volume). No server should be running.

```sh
set -eu
docker compose run --rm --no-deps -T --entrypoint sh node -ec '
  test -n "$PEPPER_EXPECTED_NODE_ID"
  test "$PEPPER_ALLOW_REGISTRATION" = false
  test -z "$(ls -A /data)"
  tar -xpf - -C /data
  test -s /data/node.sqlite
' < /private/backup/pepper-node.tar
```

### Check the actual restored volume

Before starting Pepper, use the `offline` function and same image digest above from the destination Compose directory. This example uses the standard named volume and Pepper’s container UID and GID.

```sh
set -eu
docker compose create node
cid="$(docker compose ps -aq node)"
test "$(docker inspect --format '{{.State.Status}}' "$cid")" = created
volume="$(docker inspect --format '{{range .Mounts}}{{if eq .Destination "/data"}}{{.Name}}{{end}}{{end}}' "$cid")"
test -n "$volume"
archive_user=10001:10001
offline --mount "type=volume,src=$volume,dst=/snapshot,readonly,volume-nocopy" \
  "$image" --verify < /private/receipt.json
```

Require exit 0 and the verified restored archive summary with the expected account counts. If you use a bind mount, mount the actual destination directory at `/snapshot` read-only instead. A failure means stop and investigate on a separate copy. Never start a partial restore or reuse failed conversion output.

### Final switch and recovery

Verify account and node identities, owner roles, signed history, attachments, active Pepper sessions, push routes and worker checkpoints before starting Pepper. Test in isolation first. In the destination project, start only the verified home.

```sh
docker compose start node
docker compose ps node
```

Wait for `healthy`, then check `docker compose exec -T node pepper-node id --data /data` and `docker compose exec -T node pepper-node people --data /data` against your records. Resume matching workers, with one writer per identity and one consumer per bot. Verify admin access, sign-in, queued deliveries, two-way direct and group messages, media, alerts and bot replies.

**Reissue all unused invitation, contact and bot links, including Pepper links created before conversion.** Existing contacts remain connected. Returning users should open Pepper and use the new home sign-in QR or Node ID and their Pepper passkey. The old app can no longer sign in here.

Treat network access as a possible source of new writes. Before any new writes, stop the replacement and restore this home's matching snapshot and software together if a check fails. After writes resume, freeze and reconcile or fix forward. Restoring stale data would discard acknowledged messages. Never run a pre-bridge binary against an enrolled archive or Codename against converted Pepper data.
