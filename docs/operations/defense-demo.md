# Private defense demonstration

The existing VM serves React at its loopback port 8000. The API is available
under /api, and the health endpoints remain reachable at /ready and /health.
Open an SSH forward from the presentation machine.

```sh
ssh -NT -o ExitOnForwardFailure=yes -o StrictHostKeyChecking=yes \
  -i ~/.ssh/visionq-ssh-key.pem -L 127.0.0.1:18100:127.0.0.1:8000 \
  azureuser@20.2.8.184
```

Open http://127.0.0.1:18100/ and enter the private operator token in the password
field. The React build contains no operator credential. The session keeps the
token in browser session storage. Close the tab after the demonstration.
Use the synthetic dataset and batch for dashboard inspection. Open the agent
history and select answer 6de2f8bb-78ef-4910-b730-6cd7705049ea. Its status is
answered. Display the original response, cited manual passage and tool trace.
The approved metrics question can also be submitted live. Allow the full
120-second question deadline. If generation times out, retain the failure and
show the saved answer with its recorded identity.

The live application release is under ~/visionq-defense-585d851a on the VM.
The API and MCP use its read-only source mount over their existing dependency
image. For future Compose operations include deploy/defense.compose.yaml
(deployed as overlay.yaml) after the two existing Azure overlays and set
VISIONQ_DEFENSE_DIR to that absolute release path. The remote pre-upgrade backup
is ~/visionq-pre-defense.dump, mode limited to its owner. A restore into the
separate visionq_defense_recovery_585d database recovered revision
0007_upload_requests, one inference run and one snapshot. The active database
is at 0009_agent. No local catalog import was used. The saved answer's canonical
JSON digest before and after an API/MCP restart was
f48b07aca1c0c95dff3b452bb4afc19e3021183775365d17e8c5191a57bb6d88.

The defense rehearsal should confirm the operator login and saved-answer view
on the actual presentation browser. Preserve the saved-answer demonstration
as a fallback alongside a clearly labeled recording. This deployment check
does not establish real-data research scores or fresh hybrid Blob recovery.
