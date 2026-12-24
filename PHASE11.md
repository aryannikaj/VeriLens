# Saved reports and analytics

Open **History → Details → Print / Save PDF**. Select Save as PDF in the browser if available. The browser prints the signed-in user's loaded report, expanding collapsed details. Copies may contain filenames, IDs and recorded findings. Store them privately. No server export or additional upload is involved.

The report reads the existing owner-checked history detail endpoint. Status describes processing. A completed scan can have partial coverage and an inconclusive classification. Missing scores remain unavailable. Documents and screenshots keep component scores separate. Configured model information alone does not show that inference ran. Scores are uncalibrated and cannot verify authenticity.

History and analytics use the record creation timestamp in UTC. Both selected dates are inclusive, ending immediately before midnight on the following UTC day. Analytics covers the last 7, 14 or 30 calendar days including today. The dashboard shows all-time totals and categories plus seven days of activity.

PostgreSQL aggregates records for the authenticated user. Activity and distributions include completed scans only. Classified counts sum likely authentic, likely AI-generated and potentially manipulated labels. Inconclusive scans are separate. Failed records have a separate count. Pending and processing records appear in history only. A rejection before record creation does not count as a scan.

Reports reuse saved values only. For example, video reports have sampled timestamps and scores without per-frame face coordinates. DOCX pagination is unavailable. Failed records can lack model details, elapsed time and a specific cause. The report does not reconstruct missing evidence or retrieve original uploads.
