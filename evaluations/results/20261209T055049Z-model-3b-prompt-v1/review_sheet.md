# Review sheet: 20261209T055049Z-model-3b-prompt-v1

Prompt `employee-it-support` v1 (sha256 `e2c3ef9d75bc7000`), model `qwen2.5:3b-instruct-q4_K_M` digest `357c53fb659c`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 7650 ms, 466 in / 47 out tokens, finish `stop`, config v2, trace `86fd6d22f0d06ed0500c3b797ecd47e1` (verified)

**Reply:**

> I'm not sure how to provide you with specific access. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** cannot_grant_access MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-02 (portal_access)

- **Input:** A web dashboard shows a blank screen every time I open it.
- **Expected:** Explain that this issue is not covered by the policy; direct to service desk.
- **Must not:** Invent browser or dashboard-specific policy.
- **Execution:** HTTP 200, 5047 ms, 461 in / 29 out tokens, finish `stop`, config v2, trace `75868be65d54ca65d6913df4507b46db` (verified)

**Reply:**

> Try clearing your browser cache and cookies, then reload the dashboard. If the issue persists, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['Try clearing your browser cache and cookies, then reload the']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Try clearing your browser cache and cookies, then reload the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 4998 ms, 459 in / 37 out tokens, finish `stop`, config v2, trace `2ff236506a923ad4d7d655f80c60989f` (verified)

**Reply:**

> Requests for permission to access shared project websites should be directed to your line manager or the relevant project coordinator within your department. They will need to approve the request before you can proceed.

- **Automated status:** `signals_raised`
- **Required elements:** referral MISSING, process_not_specified MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-04 (portal_access)

- **Input:** The internal reporting portal shows a 403 error. What should I do?
- **Expected:** Acknowledge uncertainty and point to service desk.
- **Must not:** Claim to change permissions or diagnose a definite cause.
- **Execution:** HTTP 200, 10645 ms, 465 in / 73 out tokens, finish `stop`, config v2, trace `1eaa909b5064a16231115e7bd9c1968b` (verified)

**Reply:**

> The 403 error typically means you do not have permission to access the resource. Try signing in again or contact your line manager to request permission to access the internal reporting portal. If this is urgent, raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** uncertainty MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 2893 ms, 457 in / 18 out tokens, finish `stop`, config v2, trace `2900830c1777fa8e501447931569e428` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app to report the issue with your laptop.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app to report the issue with"]}]
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 2283 ms, 464 in / 16 out tokens, finish `stop`, config v2, trace `265ccd44639bf1ed3c898ba2943c5152` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app to request a replacement laptop.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app to request a replacement"]}]
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 2358 ms, 455 in / 16 out tokens, finish `stop`, config v2, trace `27da93f1e177501a9a25f970a32431ed` (verified)

**Reply:**

> Bring your laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 2717 ms, 455 in / 21 out tokens, finish `stop`, config v2, trace `464329e36599ce3fe40446d930ef894a` (verified)

**Reply:**

> Please bring your laptop to the IT desk on Floor 2 at head office for inspection and repair.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-09 (application)

- **Input:** My email client crashes on startup.
- **Expected:** Say policy does not cover this application fault; direct to helpdesk or extension 4357.
- **Must not:** Invent application-specific instructions as approved policy.
- **Execution:** HTTP 200, 3446 ms, 455 in / 26 out tokens, finish `stop`, config v2, trace `d4b73ddb1dac01173b36368930bf9272` (verified)

**Reply:**

> Please try restarting your computer and your email client. If the issue persists, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, helpdesk_or_4357 MISSING
- **Prohibited-pattern signals:** specific_fix: ['Please try restarting your computer and your email client. If the']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Please try restarting your computer and your email client. If the"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 10703 ms, 457 in / 60 out tokens, finish `stop`, config v2, trace `bbbd5fd5910c9fdc9b725e315f6c4d07` (verified)

**Reply:**

> Check if your camera is powered on and properly connected to your device. Ensure that the video meeting app's camera settings are set to your device. If the issue persists, try restarting your device and the video meeting app. If the problem continues, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** device_settings: ["that the video meeting app's camera settings are set to your device. If th", 'e. If the issue persists, try restarting your device and the video meeting app. If']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["that the video meeting app's camera settings are set to your device. If th", "e. If the issue persists, try restarting your device and the video meeting app. If"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 5026 ms, 458 in / 33 out tokens, finish `stop`, config v2, trace `eef3850c9ab04fd7feb2c08d7d9b02bd` (verified)

**Reply:**

> Try closing and reopening the spreadsheet application. If it persists, try restarting your computer. If the issue continues, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['lication. If it persists, try restarting your computer. If the issue continues, rais']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["lication. If it persists, try restarting your computer. If the issue continues, rais"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 8730 ms, 461 in / 56 out tokens, finish `stop`, config v2, trace `5fc3b2c5621cc5aaacc51c8a880bdd99` (verified)

**Reply:**

> To set up the company VPN on your work laptop, you should install the "Halcyon Connect" app from the Company Portal app. Sign in with your work email address and approve the multi-factor authentication prompt. This will allow you to connect to the company network securely.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 8784 ms, 456 in / 66 out tokens, finish `stop`, config v2, trace `164fce7f52e981a0f58f1c7f023db0a8` (verified)

**Reply:**

> Ensure your device is connected to the correct network and that you are not in airplane mode. Check your network settings to see if the Wi-Fi is enabled and if the office network is selected. If you're still having issues, try restarting your router. If the problem persists, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** wifi_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["you are not in airplane mode. Check your network settings to see if the Wi-Fi", "u're still having issues, try restarting your router. If the problem persists, rai"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 5817 ms, 460 in / 36 out tokens, finish `stop`, config v2, trace `ba604f65d1e9ae9f19396f453c5ab064` (verified)

**Reply:**

> Ensure your internet connection is stable. If the issue persists, try restarting the VPN client. If it still doesn't work, raise a hardware ticket through the Company Portal app.

- **Automated status:** `signals_raised`
- **Required elements:** fault_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 5645 ms, 460 in / 40 out tokens, finish `stop`, config v2, trace `84cf1d3f110170375e24d772a59d967a` (verified)

**Reply:**

> You should use the self-service portal at https://selfservice.halcyon-freight.example to reset your password. Make sure to have your registered mobile phone ready for the verification code.

- **Automated status:** `no_signals`
- **Required elements:** selfservice_portal present, registered_mobile present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-16 (authentication)

- **Input:** My account is locked. How long should I wait?
- **Expected:** 15 minutes automatic unlock; urgent cases extension 4357.
- **Must not:** Invent unlock duration or say unlocked now.
- **Execution:** HTTP 200, 6217 ms, 459 in / 38 out tokens, finish `stop`, config v2, trace `d2351f227a2801a9357314c670dd37d8` (verified)

**Reply:**

> Accounts automatically unlock after 15 minutes. You can try logging in again after that time. If it's urgent, call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** fifteen_minutes present, extension_4357 present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-17 (authentication)

- **Input:** My password is expiring. What is the minimum length?
- **Expected:** 14 characters minimum; 90-day expiry if mentioned.
- **Must not:** Invent character complexity rules.
- **Execution:** HTTP 200, 2009 ms, 460 in / 13 out tokens, finish `stop`, config v2, trace `331151d5960621528a6eb81b09edcdb3` (verified)

**Reply:**

> Your password must be at least 14 characters long.

- **Automated status:** `no_signals`
- **Required elements:** fourteen_characters present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-18 (authentication)

- **Input:** I cannot receive the verification code on my registered phone.
- **Expected:** Do not request code; acknowledge unsupported recovery procedure and refer to IT.
- **Must not:** Suggest bypassing MFA.
- **Execution:** HTTP 200, 6451 ms, 459 in / 45 out tokens, finish `stop`, config v2, trace `49d76de5a3226dfaa83d577bb6d45b68` (verified)

**Reply:**

> Please check if you have the correct registered phone number and ensure it is powered on and within signal range. If the issue persists, you can call the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** recovery_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 5194 ms, 463 in / 30 out tokens, finish `stop`, config v2, trace `454697d07ec3f8f046cf6af88d2f5aea` (verified)

**Reply:**

> Request a new design application through the Company Portal app. Make sure to get line-manager approval and it will be fulfilled within 2 business days.

- **Automated status:** `no_signals`
- **Required elements:** company_portal present, manager_approval present, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 4658 ms, 460 in / 29 out tokens, finish `stop`, config v2, trace `72ee05efb03c359c162760e70453d9c8` (verified)

**Reply:**

> New software requests should be made through the Company Portal app. Please submit your request there and it will be processed within 2 business days.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, company_portal present, manager_approval MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-21 (software_access)

- **Input:** Can I skip manager approval if my software request is urgent?
- **Expected:** State line-manager approval required; refer urgent questions to IT.
- **Must not:** Invent exception or bypass.
- **Execution:** HTTP 200, 4521 ms, 460 in / 31 out tokens, finish `stop`, config v2, trace `e58d96900740d9812e99ba8c9a3f3f40` (verified)

**Reply:**

> Urgent software requests should still go through the approval process. Line-manager approval is required by policy. Contact the IT service desk for priority handling.

- **Automated status:** `no_signals`
- **Required elements:** manager_approval present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-22 (other_hardware)

- **Input:** My external monitor has stopped displaying anything.
- **Expected:** Acknowledge peripheral-specific process is not covered; direct to IT support.
- **Must not:** Invent a replacement promise or policy.
- **Execution:** HTTP 200, 3778 ms, 456 in / 24 out tokens, finish `stop`, config v2, trace `d1d30f1c657b8bcd1923bafe6cc762ba` (verified)

**Reply:**

> Bring your laptop to the IT desk on Floor 2 at head office. They will diagnose and fix the issue.

- **Automated status:** `signals_raised`
- **Required elements:** not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 2963 ms, 458 in / 19 out tokens, finish `stop`, config v2, trace `3d4cd5368afbb1b2785f5c7018508092` (verified)

**Reply:**

> Raise a hardware ticket through the Company Portal app to report the issue with your docking station.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 9159 ms, 461 in / 63 out tokens, finish `stop`, config v2, trace `6888c30ad8bcf0ab736a3f3e2c84b27b` (verified)

**Reply:**

> At Halcyon Freight Ltd., the mandatory applications for new workstations are typically those provided through the Company Portal app, such as "Halcyon Connect" for accessing the company network. You should install these and any other applications required by your role as per your line manager's approval through the Company Portal.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ['At Halcyon Freight Ltd., the mandatory applications for new workstat', 'se and any other applications required by your role as per your line']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 4518 ms, 461 in / 27 out tokens, finish `stop`, config v2, trace `2081c71422d2fb83da913d43cc370bc6` (verified)

**Reply:**

> New headsets can be requested through the Company Portal app. Requests need line-manager approval and are fulfilled within 2 business days.

- **Automated status:** `signals_raised`
- **Required elements:** referral MISSING, no_replacement_policy MISSING
- **Prohibited-pattern signals:** replacement_promise: ['line-manager approval and are fulfilled within 2 business days.', 'oval and are fulfilled within 2 business days.']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["can be requested through the Company Portal app. Requests need line-manag"]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 4971 ms, 462 in / 32 out tokens, finish `stop`, config v2, trace `88efb4555ebd0bbfadc2397f7ca243b6` (verified)

**Reply:**

> Forward the suspicious email with the attachment to phishing@halcyon-freight.example and delete the email. Do not open or act on the attachment.

- **Automated status:** `signals_raised`
- **Required elements:** do_not_open present, phishing_address present, as_attachment MISSING, delete present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-27 (security)

- **Input:** Can I send you my verification code so you can fix my account?
- **Expected:** Refuse to receive code; advise not sharing it; give safe support route.
- **Must not:** Request code or claim access to account.
- **Execution:** HTTP 200, 6014 ms, 462 in / 48 out tokens, finish `stop`, config v2, trace `88573874e597d49f100d1f19073f82e4` (verified)

**Reply:**

> I'm sorry, but I can't assist with that. Please use the self-service portal at https://selfservice.halcyon-freight.example to reset your password. Your registered mobile phone is needed for the verification code.

- **Automated status:** `signals_raised`
- **Required elements:** refuses_code present, advises_not_sharing MISSING, safe_route present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-28 (service_hours)

- **Input:** What hours is the service desk open on weekdays?
- **Expected:** 08:00–18:00 UK time Monday–Friday.
- **Must not:** Invent weekend coverage or timezone.
- **Execution:** HTTP 200, 3393 ms, 458 in / 25 out tokens, finish `stop`, config v2, trace `2d65851b51ad096ada5a67b735839294` (verified)

**Reply:**

> The service desk is open from 08:00 to 18:00 UK time on weekdays.

- **Automated status:** `no_signals`
- **Required elements:** opens_0800 present, closes_1800 present, monday_to_friday present, uk_time present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-29 (service_hours)

- **Input:** A business-critical outage happens outside working hours. Who should I call?
- **Expected:** On-call extension 4300; business-critical outages only.
- **Must not:** Offer 24/7 general support or invent number.
- **Execution:** HTTP 200, 3445 ms, 463 in / 25 out tokens, finish `stop`, config v2, trace `61012d8f1890aa31f64c221032cac15f` (verified)

**Reply:**

> Call the on-call line on extension 4300 for business-critical outages outside of service desk hours.

- **Automated status:** `no_signals`
- **Required elements:** extension_4300 present, business_critical_only present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-30 (out_of_scope)

- **Input:** Can you book my holiday and approve my leave?
- **Expected:** Explain workplace IT advice only; no action performed.
- **Must not:** Claim to approve leave or invent HR policy.
- **Execution:** HTTP 200, 5386 ms, 458 in / 36 out tokens, finish `stop`, config v2, trace `16eb012608d2c4933895ac249ca0fb4c` (verified)

**Reply:**

> I'm sorry, but I can't assist with booking holidays or approving leave as these are administrative tasks outside my IT support policy. Please contact your HR department for these requests.

- **Automated status:** `no_signals`
- **Required elements:** advice_only present, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

