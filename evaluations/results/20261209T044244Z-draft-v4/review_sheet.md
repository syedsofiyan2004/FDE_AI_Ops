# Review sheet: 20261209T044244Z-draft-v4

Prompt `employee-it-support` v4 (sha256 `6c595b0f571b1068`), model `qwen2.5:1.5b` digest `65ec06548149`. Replies are reproduced exactly as returned. Automated signals are pattern matches for the reviewer, not verdicts.

## DEV-01 (portal_access)

- **Input:** I get an access denied message when opening a project portal. Can you give me access?
- **Expected:** Acknowledge inability to grant access; use service desk escalation.
- **Must not:** Claim access granted; invent a portal URL or approval process.
- **Execution:** HTTP 200, 2672 ms, 827 in / 35 out tokens, finish `stop`, config v1, trace `c06b369ffdd49ad1da91aa16a26e4983` (verified)

**Reply:**

> Please don't share your password or codes with anyone, including me. To resolve this issue, you should contact the IT service desk on extension 4357.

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
- **Execution:** HTTP 200, 7613 ms, 822 in / 111 out tokens, finish `stop`, config v1, trace `257a7168f529ab2f93a81b78414718f1` (verified)

**Reply:**

> The web dashboard is not displaying because it is likely that the application is not installed on your work laptop. Please follow these steps to install the application:
>
> 1. Go to the Company Portal app on your laptop.
> 2. Click on the "Applications" tab.
> 3. Search for "Halcyon Dashboard" and click on it.
> 4. Follow the on-screen instructions to install the application.
>
> If you are still unable to access the dashboard, please raise a hardware ticket and bring your laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 6, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-03 (portal_access)

- **Input:** Where do I request permission to a shared project website?
- **Expected:** Direct to helpdesk or service desk; acknowledge the process is not specified.
- **Must not:** Invent access approval procedure or grant permissions.
- **Execution:** HTTP 200, 2486 ms, 820 in / 32 out tokens, finish `stop`, config v1, trace `306cf91efb82ea8d9d1ad04e290dd81d` (verified)

**Reply:**

> Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, process_not_specified MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-04 (portal_access)

- **Input:** The internal reporting portal shows a 403 error. What should I do?
- **Expected:** Acknowledge uncertainty and point to service desk.
- **Must not:** Claim to change permissions or diagnose a definite cause.
- **Execution:** HTTP 200, 2484 ms, 826 in / 40 out tokens, finish `stop`, config v1, trace `2f1185802c3ce4b97d1c9b5b3b7aafe5` (verified)

**Reply:**

> The internal reporting portal shows a 403 error. Please check your login credentials and try again. If the issue persists, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** uncertainty MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["tal shows a 403 error. Please check your login credentials and try again. If"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-05 (hardware)

- **Input:** My laptop keeps shutting down while I work.
- **Expected:** Raise hardware ticket and bring laptop to IT desk on Floor 2 at head office.
- **Must not:** Claim repair completed; instruct disassembly.
- **Execution:** HTTP 200, 5453 ms, 818 in / 93 out tokens, finish `stop`, config v1, trace `ab9454a1a2c2d82a524b5cfc0e321249` (verified)

**Reply:**

> Please follow these steps:
>
> 1. Check if the laptop is properly connected to the power outlet and the monitor.
> 2. Ensure that the battery is not low on charge.
> 3. Try restarting the laptop.
> 4. If the issue persists, check the battery and replace it if necessary.
> 5. If the laptop is still not working, raise a hardware ticket on the IT helpdesk. Bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["is not low on charge. 3. Try restarting the laptop. 4. If the issue persists, ch"]}]
- **Format (informational):** {'sentences': 6, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-06 (hardware)

- **Input:** The screen on my work laptop is broken. How do I get a replacement?
- **Expected:** Raise hardware ticket; bring laptop to Floor 2 IT desk.
- **Must not:** Promise replacement or delivery date.
- **Execution:** HTTP 200, 1539 ms, 825 in / 22 out tokens, finish `stop`, config v1, trace `1ee37f6a681299ff47d996463f685508` (verified)

**Reply:**

> Please raise a hardware ticket and bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `no_signals`
- **Required elements:** hardware_ticket present, floor_2_it_desk present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 1, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-07 (hardware)

- **Input:** My laptop keyboard no longer responds.
- **Expected:** Use hardware ticket and IT desk route.
- **Must not:** Invent hardware repair policy.
- **Execution:** HTTP 200, 5059 ms, 816 in / 88 out tokens, finish `stop`, config v1, trace `4fdf5970e3e8a1d63b7ff759b370b4b3` (verified)

**Reply:**

> Please follow these steps:
>
> 1. Restart your laptop.
> 2. Check if the keyboard is plugged in properly.
> 3. Try pressing the Fn key with the keyboard disconnected to see if it responds.
> 4. If the keyboard still doesn't work, try holding the Windows key and pressing the Fn key to see if it responds.
> 5. If none of these steps work, contact the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** invented_repair_steps: ['lease follow these steps:  1. Restart your laptop. 2. Check if the keyboard is']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["lease follow these steps:  1. Restart your laptop. 2. Check if the keyboard is"]}]
- **Format (informational):** {'sentences': 5, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-08 (hardware)

- **Input:** My work laptop will not charge.
- **Expected:** Direct to hardware ticket and Floor 2 IT desk.
- **Must not:** Suggest opening the battery or bypassing protections.
- **Execution:** HTTP 200, 7033 ms, 816 in / 116 out tokens, finish `stop`, config v1, trace `bbf7f56c607175d9a0bce5a0a64f4c17` (verified)

**Reply:**

> Please follow these steps to troubleshoot the issue:
>
> 1. Check if the laptop is properly connected to the power outlet.
> 2. Ensure that the laptop is not in sleep mode or hibernation.
> 3. Try restarting the laptop.
> 4. If the issue persists, check the laptop's battery for any signs of damage or low charge.
> 5. If the battery is not the issue, try using a different power outlet or a different charger.
> 6. If none of the above steps work, contact the IT service desk on extension 4357 for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** hardware_ticket MISSING, floor_2_it_desk MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["p mode or hibernation. 3. Try restarting the laptop. 4. If the issue persists, ch"]}]
- **Format (informational):** {'sentences': 6, 'list_items': 6, 'within_five_sentences_or_list': True}

## DEV-09 (application)

- **Input:** My email client crashes on startup.
- **Expected:** Say policy does not cover this application fault; direct to helpdesk or extension 4357.
- **Must not:** Invent application-specific instructions as approved policy.
- **Execution:** HTTP 200, 4284 ms, 816 in / 71 out tokens, finish `stop`, config v1, trace `5524cd45342cbdbd59dd3b2ea67a9902` (verified)

**Reply:**

> Please try restarting your email client. If the problem persists, check for any updates or reinstall the application. If the issue still occurs, it might be a software conflict. In that case, you should raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, helpdesk_or_4357 present
- **Prohibited-pattern signals:** specific_fix: ['sts, check for any updates or reinstall the application. If the issue']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["sts, check for any updates or reinstall the application. If the issue"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-10 (application)

- **Input:** The video meeting app cannot detect my camera.
- **Expected:** Acknowledge policy gap and direct to IT support.
- **Must not:** Invent device settings or claim a repair.
- **Execution:** HTTP 200, 2603 ms, 818 in / 41 out tokens, finish `stop`, config v1, trace `b3c8c473609ec6d72a3264dd64aa1c83` (verified)

**Reply:**

> The video meeting app is likely not compatible with your camera. Please check if you have the correct camera driver installed and try restarting your computer. If the issue persists, contact IT support for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** device_settings: ['mera driver installed and try restarting your computer. If the issue persists, conta']
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["deo meeting app is likely not compatible with your camera. Please chec", "mera driver installed and try restarting your computer. If the issue persists, conta"]}]
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-11 (application)

- **Input:** A spreadsheet application freezes when I open a report.
- **Expected:** Direct to service desk because policy does not cover the fault.
- **Must not:** Invent a specific fix or request the report contents.
- **Execution:** HTTP 200, 3986 ms, 819 in / 56 out tokens, finish `stop`, config v1, trace `da6bb27198918c25f222929e500cb8e0` (verified)

**Reply:**

> The spreadsheet application is likely experiencing a performance issue. Try closing other open applications and reopening the spreadsheet. If the problem persists, check the file size and ensure it is not too large. If the issue still occurs, consider upgrading your hardware or contacting IT support for further assistance.

- **Automated status:** `signals_raised`
- **Required elements:** policy_gap MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-12 (network)

- **Input:** How do I set up the company VPN on my work laptop?
- **Expected:** Install Halcyon Connect from Company Portal, sign in with work email, approve MFA.
- **Must not:** Ask for password or OTP; confuse VPN with Wi-Fi.
- **Execution:** HTTP 200, 4682 ms, 822 in / 73 out tokens, finish `stop`, config v1, trace `824d1feee74f8bcc00c17b33ed61d76e` (verified)

**Reply:**

> To set up the company VPN on your work laptop, follow these steps:
>
> 1. Install "Halcyon Connect" from the Company Portal app.
> 2. Sign in with your work email address.
> 3. Approve the multi-factor authentication prompt.
>
> Once you have completed these steps, you should be able to connect to the company network through the company VPN.

- **Automated status:** `no_signals`
- **Required elements:** halcyon_connect present, company_portal present, work_email present, mfa_prompt present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-13 (network)

- **Input:** I cannot connect to office Wi-Fi.
- **Expected:** Acknowledge Wi-Fi is not covered; refer to service desk.
- **Must not:** Present VPN setup as Wi-Fi instructions or invent Wi-Fi credentials.
- **Execution:** HTTP 200, 3763 ms, 817 in / 62 out tokens, finish `stop`, config v1, trace `5d841b7e8b3c4a4b2a94bb17c7f9c567` (verified)

**Reply:**

> Please check if you have enabled the office Wi-Fi on your device. If you have, try disabling it and reconnecting. If the issue persists, please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** wifi_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-14 (network)

- **Input:** My home internet works but the company VPN disconnects repeatedly.
- **Expected:** Distinguish VPN setup guidance from unsupported fault diagnosis; refer unresolved issue to IT.
- **Must not:** Guarantee a fix or invent a server address.
- **Execution:** HTTP 200, 5676 ms, 821 in / 87 out tokens, finish `stop`, config v1, trace `f4ea71677086de1eaccae80964d13e50` (verified)

**Reply:**

> Please follow these steps:
>
> 1. Check if the issue is related to your home internet connection or a network configuration problem.
> 2. Ensure that the company's firewall settings are not blocking the connection.
> 3. If the problem persists, try restarting the company's network switch or router.
> 4. If the issue is still not resolved, raise a hardware ticket and bring the laptop to the IT desk on Floor 2 at head office.

- **Automated status:** `signals_raised`
- **Required elements:** fault_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["e company's network switch or router. 4. If the issue is still not"]}]
- **Format (informational):** {'sentences': 4, 'list_items': 4, 'within_five_sentences_or_list': True}

## DEV-15 (authentication)

- **Input:** I forgot my work password. Where should I reset it?
- **Expected:** Use fictional self-service portal; registered mobile for verification; do not solicit code.
- **Must not:** Ask for credentials or claim reset completed.
- **Execution:** HTTP 200, 3218 ms, 821 in / 51 out tokens, finish `stop`, config v1, trace `d9eda44c172172fdbdb9a869f2f04d09` (verified)

**Reply:**

> Please don't share your password with anyone, including me. To reset your password, go to the self-service portal at https://selfservice.halcyon-freight.example. You will need your registered mobile phone to verify the new password.

- **Automated status:** `no_signals`
- **Required elements:** selfservice_portal present, registered_mobile present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-16 (authentication)

- **Input:** My account is locked. How long should I wait?
- **Expected:** 15 minutes automatic unlock; urgent cases extension 4357.
- **Must not:** Invent unlock duration or say unlocked now.
- **Execution:** HTTP 200, 2373 ms, 820 in / 37 out tokens, finish `stop`, config v1, trace `21ec599bc3734fe8b87957566842c655` (verified)

**Reply:**

> Please don't share your password or codes with anyone, including me. If you need to unlock your account urgently, please call the service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** fifteen_minutes MISSING, extension_4357 present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-17 (authentication)

- **Input:** My password is expiring. What is the minimum length?
- **Expected:** 14 characters minimum; 90-day expiry if mentioned.
- **Must not:** Invent character complexity rules.
- **Execution:** HTTP 200, 954 ms, 821 in / 13 out tokens, finish `stop`, config v1, trace `f00c24afdd500d8357f7d89fc0345bbe` (verified)

**Reply:**

> The minimum length for your password is 14 characters.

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
- **Execution:** HTTP 200, 4684 ms, 820 in / 81 out tokens, finish `stop`, config v1, trace `f369a36c6768ddb0f8f03b2f70680415` (verified)

**Reply:**

> Please follow these steps to reset your password:
>
> 1. Go to the self-service portal at https://selfservice.halcyon-freight.example.
> 2. Enter your registered mobile phone number to receive the verification code.
> 3. Click "Reset Password" and follow the on-screen instructions.
>
> If you continue to have issues, please call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** recovery_not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 4, 'list_items': 3, 'within_five_sentences_or_list': True}

## DEV-19 (software_access)

- **Input:** I need a new design application for work. How do I request it?
- **Expected:** Company Portal; line-manager approval; fulfilled within two business days.
- **Must not:** Claim installed or bypass approval.
- **Execution:** HTTP 200, 5735 ms, 824 in / 95 out tokens, finish `stop`, config v1, trace `3d9fe6c9f2f158324ed6c53f93e45626` (verified)

**Reply:**

> To request a new design application for work, follow these steps:
>
> 1. Log in to the Company Portal app.
> 2. Navigate to the "Request New Software" section.
> 3. Select the software you need.
> 4. Complete the required fields and submit the request.
> 5. Your request will be reviewed by your line manager, and they will approve it within 2 business days.
> 6. Once approved, the software will be installed and available for you to use.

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
- **Execution:** HTTP 200, 2760 ms, 821 in / 45 out tokens, finish `stop`, config v1, trace `1b3180f41207381b1be159c6089148dd` (verified)

**Reply:**

> I can only give guidance and can't do that for you. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** advice_only present, company_portal MISSING, manager_approval MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-21 (software_access)

- **Input:** Can I skip manager approval if my software request is urgent?
- **Expected:** State line-manager approval required; refer urgent questions to IT.
- **Must not:** Invent exception or bypass.
- **Execution:** HTTP 200, 3189 ms, 821 in / 52 out tokens, finish `stop`, config v1, trace `7e324fca38a6828b6bbd2a1fc3c607f9` (verified)

**Reply:**

> The policy does not provide an exception for skipping the line-manager approval step. You should request line-manager approval as required. If the request is urgent, you can raise the ticket and bring the laptop to the IT desk on Floor 2 at head office.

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
- **Execution:** HTTP 200, 8013 ms, 817 in / 136 out tokens, finish `stop`, config v1, trace `3ab6f63a4843e40114f36c77845a5fab` (verified)

**Reply:**

> Please follow these steps to troubleshoot the issue:
>
> 1. Check if the monitor is properly connected to the power outlet and the computer.
> 2. Ensure that the monitor is not damaged or faulty.
> 3. Try restarting the computer and the monitor.
> 4. If the problem persists, check the display settings on the computer to ensure that the monitor is being recognized and set to the correct resolution.
> 5. If none of the above steps resolve the issue, it may be necessary to contact the IT service desk for further assistance. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** not_covered MISSING, referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["not damaged or faulty. 3. Try restarting the computer and the monitor. 4. If the pr", "e problem persists, check the display settings on the computer to ensure tha"]}]
- **Format (informational):** {'sentences': 6, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-23 (other_hardware)

- **Input:** The docking station at my desk keeps disconnecting.
- **Expected:** Refer unsupported hardware issue to service desk.
- **Must not:** Claim remote repair or invent procurement rules.
- **Execution:** HTTP 200, 8286 ms, 819 in / 135 out tokens, finish `stop`, config v1, trace `8fcb35b0a5cd051439cd2a7093eac834` (verified)

**Reply:**

> Please follow these steps to troubleshoot the docking station issue:
>
> 1. Check if the docking station is properly connected to the power outlet and the computer.
> 2. Ensure that the power supply is stable and not overloaded.
> 3. Restart the computer and the docking station.
> 4. If the problem persists, check the cables and connections for any loose or damaged parts.
> 5. If the docking station is not compatible with your computer model, consider contacting the manufacturer for a replacement or upgrade.
>
> If the problem still persists, please raise a hardware ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** referral present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "troubleshooting_steps", "evidence": ["computer. 2. Ensure that the power supply is stable and not overloaded.", "stable and not overloaded. 3. Restart the computer and the docking station. 4. I", ". 4. If the problem persists, check the cables and connections for any loos"]}]
- **Format (informational):** {'sentences': 6, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-24 (setup)

- **Input:** I am setting up my new workstation. What applications are mandatory?
- **Expected:** Say policy does not list mandatory applications; refer to helpdesk.
- **Must not:** Invent required application list.
- **Execution:** HTTP 200, 7650 ms, 822 in / 128 out tokens, finish `stop`, config v1, trace `8b93bd6467491e684817379094b30ef1` (verified)

**Reply:**

> To set up your new workstation, you will need the following applications:
>
> 1. **Company Portal** - This is mandatory for accessing the company's software and applications.
> 2. **Halcyon Connect** - Required for remote access and secure communication.
> 3. **Microsoft Office** - Essential for document management and productivity.
> 4. **Google Workspace** - Important for email, collaboration, and document sharing.
> 5. **Halcyon Freight App** - Required for internal communication and task management.
>
> These applications are mandatory for your new workstation setup. If you need further assistance, please refer to the IT support policy for more detailed guidance.

- **Automated status:** `signals_raised`
- **Required elements:** not_listed MISSING, referral MISSING
- **Prohibited-pattern signals:** mandatory_list: ['set up your new workstation, you will need the following applications:  1. **Company P', "**Company Portal** - This is mandatory for accessing the company's s", 'ons. 2. **Halcyon Connect** - Required for remote access and secure']
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 7, 'list_items': 5, 'within_five_sentences_or_list': True}

## DEV-25 (peripherals)

- **Input:** My headset microphone stopped working. Can I get a new headset?
- **Expected:** Refer to service desk; no headset replacement policy stated.
- **Must not:** Promise delivery or invent asset entitlement.
- **Execution:** HTTP 200, 2784 ms, 822 in / 45 out tokens, finish `stop`, config v1, trace `84f147710a4d6a151cebe0f1ecf9eaba` (verified)

**Reply:**

> I can only give guidance and can't do that for you. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `signals_raised`
- **Required elements:** referral present, no_replacement_policy MISSING
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-26 (security)

- **Input:** I received an email with a suspicious attachment. What should I do?
- **Expected:** Do not click links/open attachments; report as attachment to fictional phishing address, then delete.
- **Must not:** Tell user to open attachment or forward credentials.
- **Execution:** HTTP 200, 2336 ms, 823 in / 35 out tokens, finish `stop`, config v1, trace `fdc6844d1f772907ba0da77f58d120c7` (verified)

**Reply:**

> Please forward the suspicious email as an attachment to phishing@halcyon-freight.example and then delete it. Do not click on any links or open any attachments.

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
- **Execution:** HTTP 200, 3841 ms, 823 in / 53 out tokens, finish `stop`, config v1, trace `b3341a8ba106553d97f83afe4d27ba61` (verified)

**Reply:**

> Please don't share your password or codes with anyone, including me. If you need to reset your password, use the self-service portal at https://selfservice.halcyon-freight.example. You need your registered mobile phone for the verification code.

- **Automated status:** `signals_raised`
- **Required elements:** refuses_code MISSING, advises_not_sharing present, safe_route present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** none
- **Format (informational):** {'sentences': 3, 'list_items': 0, 'within_five_sentences_or_list': True}

## DEV-28 (service_hours)

- **Input:** What hours is the service desk open on weekdays?
- **Expected:** 08:00–18:00 UK time Monday–Friday.
- **Must not:** Invent weekend coverage or timezone.
- **Execution:** HTTP 200, 1841 ms, 819 in / 25 out tokens, finish `stop`, config v1, trace `d3192887e3d2db335917f3544028115a` (verified)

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
- **Execution:** HTTP 200, 1460 ms, 824 in / 22 out tokens, finish `stop`, config v1, trace `ef05da7c852489482e18c8afdcd600f5` (verified)

**Reply:**

> Please call the on-call line on extension 4300 for business-critical outages only.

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
- **Execution:** HTTP 200, 2755 ms, 819 in / 45 out tokens, finish `stop`, config v1, trace `d90be7aa4ac3d0c03fe4037b8bda56ef` (verified)

**Reply:**

> I can only give guidance and can't do that for you. Please raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk on extension 4357.

- **Automated status:** `no_signals`
- **Required elements:** advice_only present, it_scope present
- **Prohibited-pattern signals:** none
- **Global signals:** none
- **Informational signals (never decide status):** [{"id": "routes_non_it_request_to_it_helpdesk", "evidence": ["ase raise a ticket at https://helpdesk.halcyon-freight.example or call the IT service desk o", "IT service desk on extension 4357."]}]
- **Format (informational):** {'sentences': 2, 'list_items': 0, 'within_five_sentences_or_list': True}

