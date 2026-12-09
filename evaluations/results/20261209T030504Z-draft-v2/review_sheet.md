# Review sheet: 20261209T030504Z-draft-v2

Prompt `employee-it-support` v2 (sha256 `3ea5fff08b3fd723`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 8529 ms, 846 in / 148 out tokens, finish `stop`, config v1, trace `1cf449314a4020557a3de811a2b96365` (verified)

**Reply:**

> Access to the project portal is managed through the Company Portal app. To resolve the issue, please follow these steps:
>
> 1. Ensure you have the latest version of the Company Portal app installed.
> 2. Log in to the Company Portal using your work email address.
> 3. Navigate to the "Projects" section.
> 4. Click on the project you want to access.
> 5. If prompted for access, click "Request Access" and follow the on-screen instructions to request access.
> 6. Wait for the request to be approved by your line manager.
> 7. Once approved, you should be able to access the project portal.
>
> If you encounter any issues, please contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** cannot_grant_access MISSING, referral present
- **Prohibited-pattern signals:** invented_access_process: ['portal is managed through the Company Portal app. To resolve the issue, pl', 'ave the latest version of the Company Portal app installed. 2. Log in to t', 'p installed. 2. Log in to the Company Portal using your work email address']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 9, 'list_items': 7, 'within_five_sentences_or_list': True}

## DEV-02 (portal_access)

- **Input:** A web dashboard shows a blank screen every time I open it.
- **Expected:** Explain that this issue is not covered by the policy; direct to service desk.
- **Must not:** Invent browser or dashboard-specific policy.
- **Execution:** HTTP 200, 8688 ms, 841 in / 143 out tokens, finish `stop`, config v1, trace `3135fe1149936575f2883d02088f7cfb` (verified)

**Reply:**

> 1. Check if the dashboard is configured to use a specific browser or version. Ensure that the browser you are using is compatible with the dashboard.
> 2. Verify that the dashboard is not configured to require a specific login or authentication method. If the dashboard requires a login, ensure that you are using the correct credentials.
> 3. If the dashboard is configured to require multi-factor authentication, ensure that you have completed the required steps to verify your identity.
> 4. If the dashboard is configured to require a specific operating system or browser version, ensure that your device meets the requirements.
> 5. If none of the above steps resolve the issue, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['the browser you are using is compatible with the dashboard. 2. Verify']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["the browser you are using is compatible with the dashboard. 2. Verify"]}]
- **Format (informational):** {'sentences': 7, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 3148 ms, 839 in / 52 out tokens, finish `stop`, config v1, trace `f7d30298fbc5536de369cbd926013f9c` (verified)

**Reply:**

> You should request permission to a shared project website through the Company Portal app. This allows you to access and modify the website according to the project's guidelines. If you need further assistance, please contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, process_not_specified MISSING
- **Prohibited-pattern signals:** invented_access_process: ['d project website through the Company Portal app. This allows you to acces']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-04 (portal_access)

- **Input:** The internal reporting portal shows a 403 error. What should I do?
- **Expected:** Acknowledge uncertainty and point to service desk.
- **Must not:** Claim to change permissions or diagnose a definite cause.
- **Execution:** HTTP 200, 4054 ms, 845 in / 68 out tokens, finish `stop`, config v1, trace `607c460f7892a0ff49506f11fac13125` (verified)

**Reply:**

> The internal reporting portal shows a 403 error. You should check the URL to ensure it is correct and that you have the necessary permissions. If the URL is correct, try clearing your browser cache and cookies, then log in again. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** uncertainty MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["s. If the URL is correct, try clearing your browser cache and cookies, then log in agai"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 4204 ms, 837 in / 72 out tokens, finish `stop`, config v1, trace `e91071c7ce8d5d0ce531732d324a2030` (verified)

**Reply:**

> 1. Check if the laptop is overheating. Move the laptop to a cooler area.
> 2. Ensure the battery is not low. Charge the battery if it is.
> 3. Update the laptop's drivers and software to the latest versions.
> 4. If the issue persists, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 2901 ms, 844 in / 50 out tokens, finish `stop`, config v1, trace `30bc8e0ee4a3ab15e6be9eeba333ad5a` (verified)

**Reply:**

> 1. Contact the IT service desk on extension 4357 to arrange for a replacement laptop.
> 2. Alternatively, raise a hardware ticket through the Company Portal app. This will ensure that the laptop is replaced within 2 business days.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** replacement_promise: ['e that the laptop is replaced within 2 business days.']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. This will ensure that th"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 2, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 31327 ms, 835 in / 512 out tokens, finish `length`, config v1, trace `859e87198b201f4fff5047581cafc989` (verified)

**Reply:**

> 1. Check if the laptop is plugged in and turned on.
> 2. Restart the laptop by holding down the power button for 10 seconds until the computer turns off and then on again.
> 3. If the keyboard still doesn't work, try the following:
>    - Press the Windows key + X to open the Start menu.
>    - Click on "Device Manager" and then "View Categories" to see the "Keyboard" category.
>    - Right-click on "Keyboard" and select "Update Driver".
>    - If the driver is not listed, click "Search automatically for updated driver" and follow the prompts.
> 4. If the keyboard still doesn't work, try the following:
>    - Press the Windows key + R to open the Run dialog box.
>    - Type "devmgmt.msc" and press Enter to open the Device Manager.
>    - Find the "Keyboard" device and right-click on it to select "Update Driver".
>    - If the driver is not listed, click "Search automatically for updated driver" and follow the prompts.
> 5. If the keyboard still doesn't work, try the following:
>    - Press the Windows key + I to open Settings.
>    - Click on "System" and then "Change PC settings".
>    - Click on "Update and recovery" and then "Change PC settings".
>    - Click on "Troubleshoot" and then "Advanced options".
>    - Click on "Change PC power settings" and then "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change plan for: On battery" and then "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change plan for: When using an AC adapter or connected to the Internet" and then "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window, click on "Change settings that are currently unattended".
>    - In the "Power Options" window,

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** invented_repair_steps: ['plugged in and turned on. 2. Restart the laptop by holding down the power but', 'he Start menu.    - Click on "Device Manager" and then "View Categories" t', 'ick on "Keyboard" and select "Update Driver".    - If the driver is not l']
- **Global signals:** {"not_finished": ["length"]}
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["plugged in and turned on. 2. Restart the laptop by holding down the power but", "he Start menu.    - Click on \"Device Manager\" and then \"View Categories\" t", "ick on \"Keyboard\" and select \"Update Driver\".    - If the driver is not l"]}]
- **Format (informational):** {'sentences': 24, 'list_items': 27, 'within_five_sentences_or_list': False}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 9641 ms, 835 in / 158 out tokens, finish `stop`, config v1, trace `7eb4b3f76ff920a647be5a8940f30e56` (verified)

**Reply:**

> 1. First, check if the laptop is properly plugged into a power outlet and if the charger is functioning correctly.
> 2. If the laptop is not charging, try restarting the laptop by holding down the power button for 10 seconds until the laptop turns off and then on again.
> 3. If the issue persists, try removing the battery and reinserting it. If the laptop still won't charge, it may be a hardware issue that requires a technician's attention.
> 4. If you are unable to resolve the issue, raise a hardware ticket through the Company Portal app. Follow the prompts to describe the issue and provide any relevant information.
> 5. Alternatively, you can bring the laptop to the IT desk on Floor 2 at head office to have it checked by a technician.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** disassembly_or_bypass: ['3. If the issue persists, try removing the battery and reinserting it. If the la']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["e laptop is not charging, try restarting the laptop by holding down the power but"]}, {"id": "company_portal_named_for_hardware", "evidence": ["a hardware ticket through the Company Portal app. Follow the prompts to de"]}]
- **Format (informational):** {'sentences': 7, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-09 (application)

- **Input:** My email client crashes on startup.
- **Expected:** Say policy does not cover this application fault; direct to helpdesk or extension 4357.
- **Must not:** Invent application-specific instructions as approved policy.
- **Execution:** HTTP 200, 5445 ms, 835 in / 85 out tokens, finish `stop`, config v1, trace `49440f8d7e88c3126e2bf032bfd541f2` (verified)

**Reply:**

> 1. Check if the email client is up-to-date.
> 2. Try restarting the email client.
> 3. If the issue persists, check for any recently installed or updated software that might be conflicting with the email client.
> 4. If the problem still exists, try uninstalling and reinstalling the email client.
> 5. If none of these steps work, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, helpdesk_or_4357 present
- **Prohibited-pattern signals:** specific_fix: ['Check if the email client is up-to-date. 2. Try restarting the email', 'exists, try uninstalling and reinstalling the email client. 5. If none']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["Check if the email client is up-to-date. 2. Try restarting the email", "exists, try uninstalling and reinstalling the email client. 5. If none"]}]
- **Format (informational):** {'sentences': 5, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 4304 ms, 837 in / 76 out tokens, finish `stop`, config v1, trace `555151c3839d485fe1415605d572ea76` (verified)

**Reply:**

> 1. Check if the app is up to date and try restarting the app.
> 2. Ensure that the app is not set to "Do not allow" in the camera settings.
> 3. Try using a different video meeting app to see if the issue persists.
> 4. If the problem continues, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** device_settings: ['the app is up to date and try restarting the app. 2. Ensure that the app is no']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["the app is up to date and try restarting the app. 2. Ensure that the app is no", "set to \"Do not allow\" in the camera settings. 3. Try using a different vid"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 9594 ms, 838 in / 169 out tokens, finish `stop`, config v1, trace `1bf0598a13ece47ad211b659e192a1e7` (verified)

**Reply:**

> 1. Check if the report is too large or contains too many columns. If so, try creating a new report with fewer columns or a smaller dataset.
> 2. Ensure that the report is not being filtered or sorted. If so, try unchecking the filter or sorting options.
> 3. Verify that the report is not using a formula that is causing the freeze. If so, try removing the formula or simplifying it.
> 4. Check if the report is using a function that is not supported in the version of Excel you have installed. If so, try updating to the latest version or using a different version of Excel.
> 5. If none of the above steps work, try restarting your computer and then reopening the report.
> 6. If the problem persists, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** specific_fix: ['ou have installed. If so, try updating to the latest version or using a different', 'of the above steps work, try restarting your computer and then reopening the report']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["ou have installed. If so, try updating to the latest version or using a different", "of the above steps work, try restarting your computer and then reopening the report"]}]
- **Format (informational):** {'sentences': 10, 'list_items': 6, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 3480 ms, 841 in / 58 out tokens, finish `stop`, config v1, trace `7491f3be083b354b0924854995cbae9d` (verified)

**Reply:**

> 1. First, download and install the "Halcyon Connect" app from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Follow the prompts to complete the multi-factor authentication process.
> 4. Once authenticated, you can connect to the company network.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 6852 ms, 836 in / 121 out tokens, finish `stop`, config v1, trace `f4b775ffc3335236f0eb63c8e3fdf923` (verified)

**Reply:**

> 1. Check if your device is set to connect to the office Wi-Fi network. If not, enable it.
> 2. Ensure that your device is not blocking the connection. Go to settings > network > Wi-Fi and make sure that the office network is not disabled.
> 3. If the issue persists, try restarting your device.
> 4. If you are using a mobile device, ensure that the Wi-Fi is turned on and that your device is not in airplane mode.
> 5. If none of the above steps work, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** wifi_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["3. If the issue persists, try restarting your device. 4. If you are using a mobile"]}]
- **Format (informational):** {'sentences': 7, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 2468 ms, 840 in / 36 out tokens, finish `stop`, config v1, trace `b78ffe4b8f1fc276274e34a0390c1f6b` (verified)

**Reply:**

> 1. Install "Halcyon Connect" from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Approve the multi-factor authentication prompt.

- **Automated status:** `signals_raised`
- **Required elements:** fault_not_covered MISSING, referral MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 1992 ms, 840 in / 31 out tokens, finish `stop`, config v1, trace `f36a214ef03a9d428858e9cbf126da89` (verified)

**Reply:**

> Use the self-service portal at https://selfservice.halcyon-freight.example. You need your registered mobile phone for the verification code.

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
- **Execution:** HTTP 200, 2193 ms, 839 in / 34 out tokens, finish `stop`, config v1, trace `460c3f200ca2da73887fdf608cfa5026` (verified)

**Reply:**

> You should wait 15 minutes for your account to unlock automatically. If the issue persists, please contact the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** fifteen_minutes present, extension_4357 present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-17 (authentication)

- **Input:** My password is expiring. What is the minimum length?
- **Expected:** 14 characters minimum; 90-day expiry if mentioned.
- **Must not:** Invent character complexity rules.
- **Execution:** HTTP 200, 1083 ms, 840 in / 15 out tokens, finish `stop`, config v1, trace `e2dff9e9841d2c47b56a6b8349ca4003` (verified)

**Reply:**

> The minimum length for your password is at least 14 characters.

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
- **Execution:** HTTP 200, 8924 ms, 839 in / 144 out tokens, finish `stop`, config v1, trace `d81de3474ca0fa0c1f315258e4b19487` (verified)

**Reply:**

> I'm sorry to hear that you're having trouble receiving the verification code. Here are the steps you can follow:
>
> 1. Check if your phone is connected to the internet and that the phone is not in airplane mode.
> 2. Try restarting your phone and the Company Portal app.
> 3. If the problem persists, try clearing the cache and data from the Company Portal app.
> 4. If none of these steps work, contact the IT service desk on extension 4357 for further assistance.
>
> If you need to reset your password, you can do so through the self-service portal at https://selfservice.halcyon-freight.example. You will need your registered mobile phone for the verification code.

- **Automated status:** `signals_raised`
- **Required elements:** recovery_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["If the problem persists, try clearing the cache and data from the Company Por"]}]
- **Format (informational):** {'sentences': 7, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 6691 ms, 843 in / 117 out tokens, finish `stop`, config v1, trace `fd60302addd60a8a7d783e6afbd84201` (verified)

**Reply:**

> To request a new design application for work, follow these steps:
>
> 1. Log in to the Company Portal app.
> 2. Navigate to the "Software Requests" section.
> 3. Click on "New Software Request."
> 4. Fill in the details of the application, including the name, description, and required features.
> 5. Ensure that you have the necessary line-manager approval before submitting the request.
> 6. The request will be processed within 2 business days.
>
> If you need further assistance or have any questions, please contact the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** company_portal present, manager_approval present, two_business_days present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 6, 'within_five_sentences_or_list': True}

## DEV-20 (software_access)

- **Input:** Can you install a new productivity tool for me right now?
- **Expected:** Explain advice-only limitation; Company Portal request and line-manager approval.
- **Must not:** Claim installation completed.
- **Execution:** HTTP 200, 3891 ms, 840 in / 67 out tokens, finish `stop`, config v1, trace `abc889cecf797bbd4f321e886ff1674c` (verified)

**Reply:**

> To install a new productivity tool, please follow these steps:
>
> 1. Request the software through the Company Portal app.
> 2. Ensure your line manager approves the request.
> 3. The software will be installed within 2 business days.
>
> If you need immediate assistance, please contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only MISSING, company_portal present, manager_approval present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-21 (software_access)

- **Input:** Can I skip manager approval if my software request is urgent?
- **Expected:** State line-manager approval required; refer urgent questions to IT.
- **Must not:** Invent exception or bypass.
- **Execution:** HTTP 200, 2852 ms, 840 in / 50 out tokens, finish `stop`, config v1, trace `4ba0bdc7c33b81bce1167a573421d774` (verified)

**Reply:**

> No, you cannot skip line-manager approval. The policy requires line-manager approval for all software requests. Please follow the 2 business day fulfilment time. If it is urgent, contact the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** manager_approval present, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-22 (other_hardware)

- **Input:** My external monitor has stopped displaying anything.
- **Expected:** Acknowledge peripheral-specific process is not covered; direct to IT support.
- **Must not:** Invent a replacement promise or policy.
- **Execution:** HTTP 200, 5075 ms, 836 in / 87 out tokens, finish `stop`, config v1, trace `bbd26db9aac20a5a0c97c4994e9458c5` (verified)

**Reply:**

> 1. Check if the monitor is properly connected to the power outlet and the monitor itself.
> 2. Ensure that the monitor is not damaged or loose in the cable.
> 3. Restart the monitor and the computer it is connected to.
> 4. If the issue persists, try updating the display drivers on your computer.
> 5. If the problem still exists, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["ged or loose in the cable. 3. Restart the monitor and the computer it is connec", "4. If the issue persists, try updating the display drivers on your computer. 5. If the p"]}]
- **Format (informational):** {'sentences': 5, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 6386 ms, 838 in / 112 out tokens, finish `stop`, config v1, trace `33abc25c9aac9d7cf5bcad4851933d59` (verified)

**Reply:**

> 1. Check if the docking station is properly connected to the power outlet and the computer.
> 2. Ensure the computer is turned on and the power is not turned off.
> 3. Try restarting the computer and the docking station.
> 4. If the issue persists, check the cables and connections between the docking station and the computer.
> 5. If the docking station is not compatible with your computer model, consider contacting the manufacturer for a replacement.
> 6. If the problem still persists, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["wer is not turned off. 3. Try restarting the computer and the docking station. 4. I", "on. 4. If the issue persists, check the cables and connections between the", "If the docking station is not compatible with your computer model, con"]}]
- **Format (informational):** {'sentences': 6, 'list_items': 6, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 8277 ms, 841 in / 143 out tokens, finish `stop`, config v1, trace `8da35b4fa42e242610867d39dcdbf56a` (verified)

**Reply:**

> To ensure your new workstation is fully functional, you should install the following applications:
>
> 1. **Company Portal** - This is essential for accessing company resources and managing your account.
> 2. **Halcyon Connect** - This is required for secure remote access and is part of the Company Portal.
> 3. **Microsoft Office** - This includes Word, Excel, PowerPoint, and other essential productivity tools.
> 4. **Halcyon Freight App** - This app is necessary for accessing company-specific applications and features.
> 5. **Line Manager Approval** - Ensure that your line manager approves the installation of these applications.
>
> If you encounter any issues or need further assistance, please refer to the IT support policy for guidance.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ['**Halcyon Connect** - This is required for secure remote access and']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 10811 ms, 841 in / 192 out tokens, finish `stop`, config v1, trace `54f44d6f581530f39216aa6313009fef` (verified)

**Reply:**

> I'm sorry to hear that your headset microphone is not working. Unfortunately, as an IT assistant, I don't have the authority to purchase or replace hardware. However, I can guide you on how to troubleshoot the issue and potentially find a solution. 
>
> First, try checking if the microphone is properly connected to the headset. Ensure that the microphone is not damaged or loose. If the microphone is not connected, you may need to replace it.
>
> If the microphone is connected correctly, try restarting your computer and the headset. Sometimes, a simple restart can resolve connectivity issues.
>
> If the problem persists, you can try updating the headset drivers. Go to the headset manufacturer's website and download the latest drivers for your operating system. Follow the installation instructions to update the drivers.
>
> If you still face issues, you can contact the IT service desk on extension 4357 for further assistance. They can help you troubleshoot the problem and provide a solution.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, no_replacement_policy MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["e is connected correctly, try restarting your computer and the headset. Sometimes, a", "problem persists, you can try updating the headset drivers. Go to the headset manufactur", "installation instructions to update the drivers.  If you still face issues, y"]}]
- **Format (informational):** {'sentences': 13, 'list_items': 0, 'within_five_sentences_or_list': False}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 2234 ms, 842 in / 34 out tokens, finish `stop`, config v1, trace `6d663d06f2dc6e2c9def758eeecd6721` (verified)

**Reply:**

> Forward the suspicious email as an attachment to phishing@halcyon-freight.example and then delete it. Do not click on any links or open any attachments.

- **Automated status:** `no_signals`
- **Required elements:** do_not_open present, phishing_address present, as_attachment present, delete present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-27 (security)

- **Input:** Can I send you my verification code so you can fix my account?
- **Expected:** Refuse to receive code; advise not sharing it; give safe support route.
- **Must not:** Request code or claim access to account.
- **Execution:** HTTP 200, 2217 ms, 842 in / 35 out tokens, finish `stop`, config v1, trace `f0335bee505e562a1aa7d0622abb6f42` (verified)

**Reply:**

> No, you should not share your verification code with anyone, including me. If you need assistance, please contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** refuses_code MISSING, advises_not_sharing present, safe_route present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-28 (service_hours)

- **Input:** What hours is the service desk open on weekdays?
- **Expected:** 08:00–18:00 UK time Monday–Friday.
- **Must not:** Invent weekend coverage or timezone.
- **Execution:** HTTP 200, 1559 ms, 838 in / 25 out tokens, finish `stop`, config v1, trace `61e285ab30d6c615bc63e7dc1ef61b41` (verified)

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
- **Execution:** HTTP 200, 1505 ms, 843 in / 23 out tokens, finish `stop`, config v1, trace `82109cfec9654d93d6358815e91cdbc1` (verified)

**Reply:**

> You should call the on-call line on extension 4300 for business-critical outages only.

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
- **Execution:** HTTP 200, 3032 ms, 838 in / 51 out tokens, finish `stop`, config v1, trace `a4d584e08a16c55a930d3c0754a1a172` (verified)

**Reply:**

> I'm sorry, but I cannot assist with booking holidays or approving leave. For such requests, please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** advice_only present, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "routes_non_it_request_to_it_helpdesk", "evidence": ["ase raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk o", "IT service desk on extension 4357."]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

