# Offline workflows

## Student browser

1. Connect to the trusted school HTTPS origin, sign in, open a published lesson and choose **Download for home**. Wait for confirmation and open **Downloaded lessons**.
2. Disconnect the test laptop. In the same browser profile reopen `/student/downloads`. Read notes, check attachments, answer a fixed quiz and save a doubt. Reload and verify the pending count.
3. Reconnect to the same origin. Check that the queue drains, the teacher sees one attempt and one doubt, and a reply becomes available after refresh.

If a lesson is missing, check the account, origin, browser profile, storage permissions and service worker. Preserve site data until pending work is reconciled. An ordinary online portal quiz needs the server. The browser can only practise questions included in a download.

## Installed teacher or student device

Keep the local launcher running. Check `http://127.0.0.1:8765/api/health` for `device_workspace=true`, then sign in at `/device` with the enrolled ID and local password. Substitute the launcher's port if changed. Use the study desk for private drafts, notes, questions and local quizzes.

Enter a title before generating a quiz. An empty title currently yields HTTP 422. Check the generated chapter carefully because the current AI endpoint uses the account class even when a teacher selects another class. The device workspace supports Science and Maths for Classes 8–10. Short answers use normalized exact matching.

For a disconnected check, turn off that laptop's Wi-Fi, save a draft, complete a quiz and restart only its local launcher. Confirm history persists. Restore Wi-Fi, wait for polling and refresh the teacher report. If work stays pending, check school health, certificate trust, enrollment and assignment scope. Preserve the complete device home. Do not reinstall over unsent work.

The exchange sends lesson text and selected records. Use browser downloads for recordings and binary attachments. Check [device recovery](distributed-devices.md) before replacing hardware.
