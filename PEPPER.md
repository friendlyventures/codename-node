# Move an existing home to Pepper

Keep the existing Codename node and archive during enrollment. The temporary [Compose override](compose.pepper.yaml) lets existing accounts use both apps while their operator coordinates the final switch. It closes new registrations, including previously issued invitations. It does not convert an archive.

## Before the maintenance window

1. Coordinate with the operators of homes that exchange messages or share groups with yours. Agree on recovery contacts and keep federation on Codename until everyone is ready. Use the [Codename 0.67.0 release](https://github.com/friendlyventures/codename-node/releases/tag/v0.67.0) and the [offline tool](#verify-an-offline-conversion) below. Never point a new Pepper image at an existing Codename volume.
2. Verify that each person can open the updated Codename app, use their original passkey and install [Pepper](https://peppermessenger.com/download). Check access to both betas on their actual devices. Enabling the handoff replaces the normal Codename interface on eligible accounts.
3. Use the original Compose project, directory, environment and volume. The example assumes the unmodified public `compose.yaml`. Keep any private setup binding, network options and custom mounts if adapting it. Do not start a second project against this identity.
4. Disable automatic updates, including external image updaters. Finish any pending install or rollback. Record the running version, node ID, image digest, volume mount, configuration and active accounts privately. Use the ID from the running node, never a display name or a guest’s ID.

```sh
docker compose exec -T node curl -fsS http://127.0.0.1:8781/healthz
docker compose exec -T node codename-node people --data /data
docker inspect --format '{{.Image}} {{json .Mounts}}' "$(docker compose ps -q node)"
```

Stop if the active version is newer than 0.67.0. This release needs a container upgrade so the fallback binary understands both apps. The regular launcher can select a newer signed slot from disk. The override starts the bundled binary directly, so in-app node updates pause and the existing launcher slots stay on disk. Use the absolute binary path below for CLI commands during this window.

## Stage with enrollment off

Save `compose.pepper.yaml` next to `compose.yaml`. In the private project `.env`, set `BRIDGE_HOME_ID` to the original 64-character lowercase hexadecimal node ID and `BRIDGE_SCOPE=off`. Check for shell variables that would override those values. Keep this file private. Both values are required. The override supplies the three official Pepper Play signing origins. Do not add debug or upload certificates.

```sh
docker compose -f compose.yaml -f compose.pepper.yaml config --quiet
docker compose -f compose.yaml -f compose.pepper.yaml pull node
```

Confirm the node image index matches `sha256:2a55e9a397700b40576cb8b6256e60edf9d1d9d46d5e57e64e047e3b9d1efa65` and check the resolved project and volume privately. Drain traffic, stop bot workers and stop the node with `docker compose stop -t 45 node`. Make a consistent, encrypted backup of **all** of `/data`, including hidden files, keys, member directories, media, SQLite sidecars and launcher slots. Preserve permissions, worker state and configuration. Rehearse restoration on a separate, offline copy before proceeding. Never run two networked copies of a node.

Run this block now and after each deliberate scope change. Use both files for every recreation, including in your deployment automation. A plain `docker compose up` can remove the override.

```sh
docker compose -f compose.yaml -f compose.pepper.yaml up -d --wait --wait-timeout 120 node
docker compose exec -T node curl -fsS http://127.0.0.1:8781/healthz
docker compose exec -T node /usr/local/lib/codename/codename-node people --data /data
```

Check health, version 0.67.0, unchanged node ID, account roster, owner admin access and existing chats. Keep setup private on loopback. The ID pin prevents an empty volume from becoming a new home. It cannot substitute for checking mounts before startup. Stop on any mismatch and do not delete volumes or update journals.

## Enroll in stages

- For one verified person set `BRIDGE_SCOPE=account:ACCOUNT_ID`, replacing `ACCOUNT_ID` with their exact lowercase account ID from `people`. Repeat the block above. Only that account should get the handoff. A guest uses the same public **home** ID for sign-in as the owner.
- In Codename, confirm the original passkey and save the new passkey for `peppermessenger.com`. In Pepper, sign in within 24 hours. If opening Pepper fails, use the private setup page’s **Pepper** sign-in QR or copy its sign-in link. Never share registration links as a substitute. Verify the same chats, groups, media, pins, notifications and other devices. Keep both apps installed.
- The scope is a single account or the entire home. Replacing one ID with another withdraws Pepper access for the first person. Only once **every** active account is ready and the operators agree, set `BRIDGE_SCOPE=1` and repeat the block. Verify fresh Pepper sign-in for every owner and guest. Saving a passkey alone is insufficient.
- To suspend the handoff, set `BRIDGE_SCOPE=off` and repeat the block. This also suspends existing Pepper access. It does not erase staged keys, sessions or push routes. Check that Codename reconnects. Keep the bridge binary and the same archive. Activation marks the archive for bridge-aware readers even after suspension. Never lower the database version manually.

## Report enrollment without exposing accounts

Save [pepper-status.py](pepper-status.py) alongside your Compose file. Count the expected active accounts from your original roster, including the owner and all guests, excluding retired accounts. Replace `3` with that number. For the running public Compose service, run the following on its Docker host.

```sh
docker run --rm -i --network none --read-only \
  --volumes-from "$(docker compose ps -q node):ro" \
  python:3.12-alpine python -B - /data 3 < pepper-status.py
```

Alternatively, use Python 3.10+ on a **stopped, checkpointed copy** with `python3 pepper-status.py /private/snapshot 3`. Never delete SQLite sidecars. The live command mounts the archive read-only and reads committed WAL entries. Each account is sampled separately, so repeat the check on the frozen snapshot.

Share only the aggregate JSON with the other operators. Exit 0 means the expected active count matched, every active account had a confirmed Pepper sign-in and a registered Pepper device, and no unresolved contact requests remained. Exit 1 means hold. Exit 2 means the tool could not verify the archive. Treat any failure or missing report as a stop. Push routes are optional and counted separately.

**A passing report never authorizes cutover.** Device records cannot establish that a user still controls a passkey, every device has moved, or push delivery works. Verify these separately with each person.

## Verify an offline conversion

This is an offline maintenance operation for an enrolled transition node.
The image cannot authorize a cutover. Wait for the coordinated switch,
verify the owner and each active guest can sign in to Pepper, and confirm
the expected active account count independently. Resolve contact requests
and drain work on every participating node. Stop writers, launchers and
bot workers, back up the complete volume privately and rehearse restoration.
Use a fresh, stopped, checkpointed **copy** including the registry, keys,
hidden files and media. Avoid network filesystems and never discard SQLite
sidecars. Keep the original available for rollback.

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
expected=2  # Replace with the confirmed count, including the owner.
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

For the import example in Pepper’s archive instructions, the directory containing `node.sqlite` is **`/private/converted/pepper`**. Use that path as the argument to `tar -C`. Keep the converted archive private and verify that the tar contains `./node.sqlite` at its root before restoring it to a fresh volume.

## Final switch and recovery

Resolve outstanding contact requests, finish deliveries and drain bot work. Schedule a shared freeze across all participating homes. Keep serving the bridge if anyone is missing, a peer is unprepared or the conversion and verification tools are unavailable.

Stop all writers and take fresh, recoverable backups. Convert stopped snapshots offline into separate empty destinations. Verify account and node identities, owner roles, signed history, attachments, active Pepper sessions, push routes and worker checkpoints before following [Pepper’s archive instructions](https://github.com/friendlyventures/pepper-node#moving-an-existing-archive). Test direct and group delivery with isolated peers. Switch federation and workers together, with exactly one writer per identity.

Before accepting new writes, restore the matching stopped snapshot and matching software together if a check fails. After writes resume, freeze and reconcile or fix forward. Restoring stale data would discard acknowledged messages. Never run a pre-bridge binary against an enrolled archive or Codename against converted Pepper data.
