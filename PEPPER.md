# Move an existing home to Pepper

You can move one home at a time. Everyone with an account on your node can choose when to start. Contacts and group members hosted elsewhere can stay on their current nodes. You don’t need to arrange a shared outage or exchange account lists.

There are two steps. A normal Codename update lets people start using Pepper. Later, when every active account on your home is ready, you switch your node during a short local maintenance window. **Never point a Pepper image at the original Codename volume.**

## 1. Offer the move with a normal update

Use your original Compose project, directory, configuration and volume. Keep private setup bindings, network settings and any custom mounts. Record the running node ID, active accounts, image digest and mounts privately. Check your backup and restore procedure before upgrading. If you use the [older pilot override](#existing-pilots), use `/usr/local/lib/codename/codename-node` in place of `codename-node` in the command below to avoid running an older launcher slot.

```sh
docker compose exec -T node curl -fsS http://127.0.0.1:8781/healthz
docker compose exec -T node codename-node people --data /data
docker inspect --format '{{.Image}} {{json .Mounts}}' "$(docker compose ps -q node)"
```

Install **Codename Node 0.68.0** or a compatible successor via **Manage node → Updates** or **Settings → Account & node → Node updates**. If you enabled automatic updates, you can wait for the normal installation window. If the launcher requires a newer container, follow the [container update instructions](README.md#update).

Wait for the health check to complete, then verify the version, unchanged node ID, accounts, admin access and chats. A trial can display the new version before it enables enrollment. Once people start enrolling, keep the complete archive and a compatible launcher and binary together. Older software may no longer be able to open the data.

The standard Compose file needs no edits. Leave `CODENAME_PEPPER_MIGRATION` unset. This offers the move to existing accounts without changing your registration or automatic update preferences. New accounts created on Codename during enrollment also need to move.

### What people see

1. Update Codename and connect to the node. Older apps ignore the optional offer. Choose **Not now** to keep chatting for this launch and return through **Settings → Move to Pepper**. If you can’t yet install [Pepper](https://peppermessenger.com/download) with your tester account, wait here.
2. Confirm the Codename passkey and save a new passkey for `peppermessenger.com`. Choose **Open Pepper** and sign in with the new passkey within 24 hours. If you cancel, try again in Pepper while the registration is valid. If it expires, check status in Codename and restart setup.
3. If opening Pepper fails, use the private setup page’s Pepper sign-in QR or copy its sign-in link. A guest uses the same public **home** ID as the owner. Keep invitation links separate from sign-in links.
4. Verify chats, groups, media, pins and notification preferences. Link or sign in on every device you use. After the first successful sign-in, look for **Open Pepper** in Codename Settings. Keep both apps installed until you’ve confirmed access. Local drafts and unsent messages don’t move.

### Existing pilots

The old [Compose override](compose.pepper.yaml) pins Codename 0.67.0, starts the bundled binary directly and pauses in-app updates. It also closes registration. Keep it only for an intentional pilot. Do not apply it to a newer deployment.

To leave that pilot, first take a [stopped backup](#protect-a-stopped-copy). Review the original project’s resolved configuration privately. Restore the normal launcher with a verified 0.68.0 or later compatible Codename image, the **same** volume and network, the original `CODENAME_EXPECTED_NODE_ID` pin and your chosen `CODENAME_ALLOW_REGISTRATION` policy. Retain those settings in the service environment when removing the override from deployment automation. Check for older launcher slots and pending updates. Stop on a mismatch. Never delete the update journal or lower the archive version manually.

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

**A passing report never authorizes cutover.** Device records cannot establish that a user still controls a passkey, every device has moved, or push delivery works. Verify these separately with each person.

## 3. Switch this home

Select **Pepper Node 0.68.0** or a compatible successor. It can exchange messages with Codename peers while your contacts migrate independently. Prepare the target image, matching Pepper workers and the converter below before interrupting service. Rehearse the procedure in isolation. Allow time for a full copy and verification of all media.

### Protect a stopped copy

Pause automatic updates and new registrations. Finish pending installs or rollbacks and drain deliveries and bot work. Stop this home's workers and any other writers, then run `docker compose stop -t 45 node` in the existing project. Verify a clean stop and prevent automatic restarts. Make an encrypted backup of **all** of `/data`, including hidden files, keys, member directories, media, SQLite sidecars and launcher slots. Preserve permissions, worker state and configuration. Verify restoration on a separate offline copy. Keep the original untouched.

### Verify an offline conversion

Use a fresh, stopped, checkpointed copy on private local storage. Never discard SQLite sidecars. Repeat the enrollment check against the copy and compare the count with the local roster. If anyone is missing, restore normal service on the original node and wait.

The digest below pins the offline conversion tool for Linux AMD64 and ARM64. It has a separate purpose from the running node.
Pull it before going offline. The following shell example uses an unprivileged
host user who owns the snapshot and will own the new archive. Use the
corresponding container UID and GID if your Docker installation remaps IDs.
The input directory must have mode 0700. Allow space for a second archive
plus SQLite journals. Choose a **new**, separate destination on private storage.

```sh
set -eu
image='ghcr.io/friendlyventures/codename-node@sha256:d2ae95845672f9879d76453df95c419aad666d77df95eedfa54ca8412391343b'
docker pull "$image"
offline() {
  docker run --rm --pull=never --read-only --network none --cap-drop ALL \
    --security-opt no-new-privileges:true --user "$(id -u):$(id -g)" \
    --tmpfs /tmp:rw,nosuid,noexec,nodev,size=128m "$@"
}
offline "$image" --self-test
expected=3  # Replace with the confirmed count, including the owner.
mkdir -m 700 /private/converted
offline --mount type=bind,src=/private/stopped,dst=/snapshot,readonly \
  --mount type=bind,src=/private/converted,dst=/output \
  "$image" --convert "$expected"
```

Without arguments the container only prints help. The self-test generates
disposable data in memory, checks conversion and device promotion and requires
rejection of deliberately damaged signed history. Conversion audits the source,
stages the converted archive, checks the expected count and retained devices,
then compares signed history and the projected tables before publishing
`/private/converted/pepper`. Never use a failed run's output. Only proceed
after a successful exit and the verified summary, then follow the recovery steps below before reopening writes. The image
never starts either node.

Package the verified Pepper directory for the [standard restore procedure](https://github.com/friendlyventures/pepper-node#moving-an-existing-archive). Use an empty, private backup directory and a fresh filename. Protect the tar as a credential. The `-C` argument must name the directory directly containing `node.sqlite`.

```sh
umask 077
tar -cf /private/backup/pepper-node.tar -C /private/converted/pepper .
tar -tf /private/backup/pepper-node.tar | grep -Fx ./node.sqlite
```

Stop if either command fails. Use this tar with a fresh Pepper volume, the original Node ID and the Pepper image version you selected above. Keep the Codename backup and the converted archive separate.

### Final switch and recovery

Verify account and node identities, owner roles, signed history, attachments, active Pepper sessions, push routes and worker checkpoints before starting Pepper. Test in isolation first. Start only the converted home and its matching workers, with one writer per identity and one consumer per bot. Verify sign-in, queued deliveries, two-way direct and group messages, media and bot replies. Reissue invitation, contact and bot links.

Treat network access as a possible source of new writes. Before any new writes, stop the replacement and restore this home's matching snapshot and software together if a check fails. After writes resume, freeze and reconcile or fix forward. Restoring stale data would discard acknowledged messages. Never run a pre-bridge binary against an enrolled archive or Codename against converted Pepper data.
