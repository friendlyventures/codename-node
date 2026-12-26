# Codename Node

Run your own messaging node in one container. A node supports an owner and up to 31 other people, each with their own identity, passkey, contacts and message archive. Phones and nodes connect over Iroh. No VPN account, inbound internet port or separate relay container is required.

Use the latest Codename app on iPhone, Android, [Mac](https://friendlyventures.github.io/codename/) or [Windows](https://github.com/friendlyventures/codename-windows/releases/latest). The invitation page links to TestFlight. External installs depend on Apple’s beta review. After installing, tap the original invitation again.

**Moving to Pepper?** From Codename Node 0.68.0, the standard [node update](#update) lets people move when they’re ready. Updated Codename apps offer **Move to Pepper** and **Not now**. Keep the existing node and archive running during enrollment. Follow the [operator guide](PEPPER.md) for the separate switch to Pepper Node. Other homes can stay online.

## Start with Docker Compose

Upgrade from 0.10.x or later in place. Older pilots require a fresh volume.

Save [compose.yaml](https://raw.githubusercontent.com/friendlyventures/codename-node/main/compose.yaml) in its own directory. From that directory run

```sh
docker compose up -d
```

Or run the [public image](https://github.com/orgs/friendlyventures/packages/container/package/codename-node) directly on Linux AMD64 or ARM64 with a persistent volume.

```sh
docker run -d --name codename-node --restart unless-stopped \
  -p 127.0.0.1:8782:8782 -v codename-node-data:/data \
  ghcr.io/friendlyventures/codename-node:latest
```

Choose one method. Each example uses its own volume. The node creates its identity automatically on an empty volume. To pin a specific release, replace `latest` with a verified tag such as `0.68.0`. A pinned image needs an explicit change when you upgrade the container.

## Join a node

1. Open [the setup page](http://127.0.0.1:8782/) on the Docker host. For a remote host, forward the port with `ssh -N -L 8782:127.0.0.1:8782 user@server` and open the page on your laptop.
2. In Codename on your iPhone, tap **Scan QR code**. Choose **Create account**, enter your name and any required registration password, then save your own passkey.
3. Let others scan the same QR, or choose **Copy QR image** or **Copy private link** to send it privately. Each new member becomes a contact of the owner. Other members keep separate contacts and chats.

The owner can also use **Profile → Invite someone** to share a one-use link that expires after 24 hours. **Cancel invitation** invalidates that link. To connect with an existing account, use **Share contact** in Chats. Verify the other person’s **Account ID** before approving a contact request. The **Node ID** on the setup screen identifies the server.

## Registration settings

**Keep the setup port private.** Registration is open by default. Anyone with the shared QR code or its link can register unless you set a password. The first person to register becomes the node owner. Create your account before sharing the code.

| Docker environment variable | Effect |
| --- | --- |
| `CODENAME_ALLOW_REGISTRATION` | Set to `false` for recovery only. This blocks new accounts even from previously issued links. Default is `true`. |
| `CODENAME_REGISTRATION_PASSWORD` | Optional nonempty password for new accounts, including one-use invitations. Share it separately. Leave the variable unset to skip it. |

With the public Compose file, set these variables in a private `.env` beside `compose.yaml`, then run `docker compose up -d`. Docker administrators can inspect environment variables. Existing accounts keep working when settings change. The shared registration link survives restarts and works again if you reopen registration. If it leaks, close registration or set a new password before reopening.

## Recover an account

Scan the node’s QR code. Choose **I already have an account** or, if registration is closed, **Recover with passkey**. Select the passkey you saved for that node. A replacement phone gets a new device credential and syncs the existing chats. Other signed-in devices stay connected. A display name or another invitation cannot recover an account. There is no reset for a lost passkey.

To revoke a lost phone, list the account and device IDs and revoke the matching device. Omit `--person ACCOUNT_ID` for the owner.

```sh
docker compose exec node codename-node people --data /data
docker compose exec node codename-node devices --data /data --person ACCOUNT_ID
docker compose exec node codename-node revoke --data /data --person ACCOUNT_ID --id DEVICE_ID
```

## Log out or delete an account

**Profile → Log out** revokes the current device and removes its local messages and drafts. Sign back in with the node QR and your passkey. If the node is unreachable, **Clear this phone only** removes the local copy and leaves the server session unconfirmed. An operator can revoke that device.

**Profile → Delete account** requires an online device, typing `DELETE` and verifying the account’s passkey. The node erases that person’s archive, profile, invites and credentials, then rejects all their devices. Remove the obsolete passkey from your password manager separately. This cannot erase offline copies, backups or other people’s messages. A phone clears its local archive when it learns its session was revoked.

Contacts on updated nodes see **Deleted account** and keep a read-only chat. The node retries authenticated notifications to known contacts and pending requests for up to seven days. Until acknowledged or expired, it retains the endpoint key and remaining destination IDs. A retired member endpoint stays available for at least ten minutes to reject stale sessions. A node offline for the whole period may miss the notice. A recipient keeps the retired ID to prevent reconnection.

Deleting the owner keeps the node ID, setup QR, registration settings and other accounts intact. The node no longer has an owner account. Use the node QR for new members. New registrations get fresh account IDs and no automatic contact with the former owner.

## Update

From image 0.63.0 onward, the node owner can open **Manage node → Updates** in the private web admin or **Settings → Account & node → Node updates** in a paired app. Choose **Update** to install a signed application release. You can close the app once the node accepts the request. Everyone reconnects briefly.

Automatic installation is off by default. Enable **Automatic updates** to choose a daily two-hour window for the whole node. The node stores the window in UTC and the controls show local time. Changes apply across owner devices. The node checks for releases at startup and roughly every six hours even when all apps are closed.

Updates run inside the container. Allow outbound HTTPS to GitHub and its release asset hosts. Keep at least 256 MiB free and allow execution on the data volume for in-app installs. The launcher verifies the release signature and compatibility before switching. If the new version fails its health checks, the previous application resumes on the current archive and the failed version is blocked. Keep regular backups, including the hidden `/data/.codename-updates` directory.

### When the app can’t update the node

The signed 0.68.0 release accepts 0.66.0 and 0.67.0 on a compatible launcher. Earlier versions, a direct binary entrypoint or a disabled launcher need a host upgrade. Investigate failed trials before retrying. Never remove the launcher journal to force an update. For a pilot override, follow [Existing pilots](PEPPER.md#existing-pilots) first.

Record your Node ID, accounts, deployment settings, mounts and image digest privately. Stop workers and writers. Back up the complete stopped volume, including hidden files, and verify an isolated restore. Keep the original volume and project name. A host replacement bypasses automatic trial rollback.

**Compose.** In the existing project, check the effective image with `docker compose config --images`. If the tag or digest is pinned, update it in your file or deployment variables first. For example, use `ghcr.io/friendlyventures/codename-node:0.68.0`. Pulling an unchanged pin keeps the old image. Preserve the original volume, Node ID pin, private setup address, registration policy and network settings.

```sh
docker compose config --images
docker compose pull node
docker compose up -d --no-deps node
docker compose ps node
docker compose exec -T node curl -fsS http://127.0.0.1:8781/healthz
docker compose exec -T node codename-node people --data /data
```

**Docker Run.** Pull the selected image with `docker pull ghcr.io/friendlyventures/codename-node:0.68.0`. Keep the original container stopped with automatic restart disabled. Recreate it under a distinct container name using your original run options, the same named volume or bind mount at `/data`, and the new image. Never start both copies. Run the two checks above with `docker exec CONTAINER` in place of `docker compose exec -T node`.

**Manually installed binaries.** Rehearse on a private copy first. Use a matching node executable and setup assets from the same release with your service manager’s original data path, service user, registration policy and bindings. If you cannot verify that combination, test the supported container on an isolated copy before replacing your service.

Wait for health, then compare the actual running version and ID, roster, admin access, registration policy and chats with your records. Stop on any mismatch. Keep new writes intact if repair is needed. Resume your workers only after verification.

### Direct connections in 0.33.0

Update your node and apps to let them connect directly when the network permits. Two updated nodes can also exchange messages directly. A connection can start on a relay, move to direct UDP and fall back to the relay if the network changes. Older versions keep using relays.

The existing Compose file works without new port mappings. Leave outbound HTTPS available for relays. Direct connections also need outbound UDP and reply traffic. Some routers and Docker networks prevent a direct path. Keep the setup page private.

During connection setup, peers that know your endpoint ID can learn network addresses before the node checks account credentials. Codename does not publish those addresses to a public directory. For troubleshooting, temporarily add `CODENAME_LOG_PATHS: "1"` under the node’s `environment` in Compose and run `docker compose up -d`. Check `docker compose logs node` for `path=direct` or `path=relay` on device responses and outgoing direct messages.

### What changes in 0.20.0

Update both your node and your apps to use automatic relay failover. Codename can switch between Iroh’s US East and US West relays without changing your node ID, invitations or setup QR. Both regions share a provider, so a wider outage can still delay delivery.

If you restore a backup that predates incoming messages, two updated nodes can recover those messages and photos from the sender’s archive. Recovered history does not create new alerts. Keep your own backups. Recovery depends on the original identities, contacts and sender’s archive, and cannot reconstruct lost outgoing messages. Conflicting history pauses outgoing delivery to that contact.

## Message status

**Sent** means your node stored the message and will retry delivery if needed. **Delivered** means one of their devices acknowledged it. **Read** means the message appeared in their active chat.

## Notifications

The stock image supports notifications on iPhone, Android and Mac starting with **node 0.18.0**. The node needs outbound HTTPS access to `codename-push.friendly-ventures.workers.dev`. No extra container, inbound port or operator setup is required.

1. Open **Profile → Notifications** on each device. Choose previews or generic alerts and allow notifications in system settings.
2. Keep the app open while it verifies that this device can receive notifications. On Android, use a device with Google Play services and enable the **Messages** notification channel.
3. To test, put the apps in the background and have a contact send a new message. Keep the chat closed on your other devices until the alerts arrive.

With **node 0.19.0 or later**, update and open each app once to sync its notification settings. Your node sends alerts to each device you enabled. Read a message on one device to clear its alert on the others. This works with icon badges off. If a device is offline or its operating system delays background updates, open the app to sync. Dismissing an alert by itself leaves the message unread.

If verification fails, check the running version with `docker compose exec node codename-node --version` and confirm the node can reach the gateway. Wait 90 seconds between challenges. After three unconfirmed attempts within 15 minutes, wait for that window to end. Use **Off** in Profile to disable alerts on that device. Messaging still works without notifications.

Android build 22 and later show setup issues in Profile and automatically repair missing notification routes on reconnect. On Android build 21, switch **Off** and enable notifications again to repeat verification or update to the latest Play beta.

With previews on, the node encrypts the sender and message separately for each device. Updated apps can show a cached contact photo or initials. Generic alerts omit the sender and message. Your device’s lock screen settings control what others can see.

The push gateway and Apple or Google see delivery timing and, if enabled, the unread count. Updated devices also receive opaque tags for the 16 most recent unread messages. The number of tags and changes to the list can reveal unread activity even with badges off. Each device uses different tags. Older alerts may disappear while their messages remain unread in Chats.

## Trust and privacy

Use test conversations. Contacts can see your profile photo, typing activity and delivery and read receipts. Node operators can read the archives on their nodes. There is no device-to-device end-to-end encryption. Protect the data volume. A passkey authenticates a person to their node and cannot restore a deleted archive. Iroh relays can observe endpoint IDs and traffic patterns. The Codename domain provides iPhone link handling, passkey association and the install page. Invitations carry their private code in the URL fragment. The node verifies passkeys and stores account data.
