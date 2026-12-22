# NetVision demo checklist

Use your own hotspot and laptop. Avoid disrupting other users. Pair Telegram before recording, keep the console off camera and hide private network details.

| Time | Action | What to explain |
| --- | --- | --- |
| 0–15 s | Open Overview and select Wi-Fi. | Byte counters show actual laptop traffic and the gateway card shows the latest ping. |
| 15–30 s | Select a target in Topology. | Compare its latency with the local gateway. Public checks follow the Windows route. |
| 30–55 s | Turn off mobile data while leaving the hotspot active, if the phone allows it. | With no alternate internet route, the gateway can still respond while public checks fail. |
| 55–75 s | Restore mobile data. | Show a new reply and the incident entry. Telegram can deliver queued warnings after reconnection. |
| 75–90 s | Show a redacted PDF or the timeline. | Explain why missing samples are excluded from the reachability percentage. |

If mobile data and hotspot cannot be controlled separately, demonstrate a Wi-Fi disconnect and label it as a local disconnection. Allow extra time for retries. A previously saved report will not update during the demo. Generate a new snapshot after the recovery.

## Verify before recording

- [ ] The Live indicator appears and timestamps advance.
- [ ] Traffic changes while loading a page.
- [ ] The alert test reaches the intended private chat if enabled.
- [ ] The incident view records a failure and a subsequent reply.
- [ ] Ctrl+C stops the launcher and a second launch succeeds.
