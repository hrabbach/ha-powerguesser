# Privacy and data use

This document explains what happens to your data if you choose to share a profile file with the PowerGuesser project. The English text is the authoritative version. A German translation is in [PRIVACY.de.md](PRIVACY.de.md).

Uploading is optional and off by default. It has its own consent on the **Share** tab of the PowerGuesser panel, separate from the consent for the language-model (LLM) endpoint that learning uses (see [Configuration](CONFIGURATION.md)). Building, previewing and downloading the profile file never send anything. Nothing is uploaded until you give the upload consent, and it stops when you withdraw it.

## Who is responsible

The controller of the data you upload is the owner of the PowerGuesser project:

- Name: rabbIT systems UG (haftungsbeschränkt)
- Postal address: Untere Benrather Straße 25, 42697 Solingen, Germany
- Managing director: Holger Rabbach
- Commercial register: Wuppertal local court (Amtsgericht Wuppertal), HRB 27064
- Contact (role mailbox, also used for removal requests): info@rabbit-systems.com

No data protection officer has been appointed.

## What is collected

**The profile file.** This is the file the Share tab builds and describes in its preview. The bytes that are uploaded are the bytes you can download from that tab. It contains:

- signatures and fingerprints of your devices and candidates, with one category each;
- power traces and captures, with times relative to the start of each run;
- validation results;
- the local hour of day (0 to 23) at which each run started, and how the runs of a device spread over the 24 hours and the 7 weekdays;
- when per-phase power is configured, the electrical phase each load mostly sits on.

The file format itself is unchanged. From 0.9.0, however, the phase share of a learned state is read over the whole switch-on step instead of its first reading, so phase shares in files uploaded before and after 0.9.0 are read differently.

The file contains no names, no entity IDs, no location, no time zone, no dates, and none of your solar, grid or battery series.

**The time pattern makes the file easier to link to a household.** The local hour of day and the spread of runs over the 24 hours and the 7 weekdays show when a household uses its devices. The file has no dates, no weekday per run and no time zone, but the pattern itself can still be recognised. The Share tab says so next to the file contents.

**The power window (only when you switch it on).** The power window is a separate setting that is off by default. When it is on, the file also contains one stretch of the last 28 days of whole-house power and of the part PowerGuesser cannot explain, as means of at least 5 minutes with times relative to the start of the stretch. It has no dates or clock times, but its diurnal structure, such as when a house is empty or when the sun rises, can still be read from the values. Uploading needs the separate upload consent as well: the power window setting itself sends nothing.

**Sent with every upload, outside the file.**

- A random sharing ID. It is created when you give the upload consent, it is not derived from your Home Assistant instance or from any device, and a new one is created if you consent again. The Share tab shows only its first 8 characters.
- The SHA-256 checksum of the file.
- The file format version.
- A fixed User-Agent, `PowerGuesser`, with no version number.

These travel as request headers (`X-PG-Install`, `X-PG-Sha256`, `X-PG-Schema` and `User-Agent`); they are not part of the file.

**What you confirm.** To give the consent you tick a box saying that you are entitled to share this household's data and that other occupants are informed.

## Purpose

Improving how PowerGuesser detects household devices, including training models. Nothing else.

## Legal basis

Your consent (Art. 6(1)(a) GDPR). Providing the data is voluntary, and PowerGuesser works the same without it. You can withdraw your consent at any time on the Share tab, with one action. Withdrawing stops all uploads and removes the sharing ID from your device. It does not affect the processing that happened before you withdrew.

## Recipient and storage

The file is sent over HTTPS to the PowerGuesser collection server at collect.powerguesser.rabbit-systems.com, run by the controller, and to nowhere else. Files are stored privately and are never published raw. Access to the stored files is limited to the controller.

Hosted in: Germany, at OVH (European Union).

The data is not transferred outside the European Union.

## Connection data

The collection server application logs no IP addresses. The reverse proxy in front of it keeps IP addresses for at most 5 days to prevent abuse, then deletes them automatically.

To limit abuse the application also counts requests per network, using the first 24 bits of an IPv4 address or the first 48 bits of an IPv6 address as the proxy passes them on. It uses a salted one-way hash that is held only in memory. The salt is replaced every 24 hours and nothing of this is written to disk.

## Retention

Each file is deleted automatically 24 months after it was received. Models already trained from it are not affected. The server counts 730 days and runs the deletion daily.

A new upload with the same sharing ID replaces the previous file. If you withdraw and consent again you get a new sharing ID, and the files received under the old one stay until they expire, unless you ask for their removal.

## Removal on request

Files cannot be deleted from this panel. You can ask for their removal by email to info@rabbit-systems.com, quoting the first 8 characters of your sharing ID. Once consent is withdrawn this device no longer shows the ID, so note it before you withdraw if you may want that. Without a request, files are kept until they expire.

The controller deletes every stored file whose sharing ID starts with those 8 characters. The first 8 characters are how your files are found; without them the files cannot be found.

## Your rights

You can withdraw your consent at any time on the Share tab. You may ask the controller for information about the data stored under your sharing ID by email to info@rabbit-systems.com, quoting the first 8 characters of your sharing ID, and you may ask for its removal as described above. You may complain to a data protection supervisory authority, for example in the member state where you live or work.

There is no automated decision-making based on the data.

## Changes to this document

If the purpose, the recipient, the retention, the hosting, the controller, the kinds of data or the removal statement change, the Share tab asks for your consent again before anything more is sent. Until you consent again, nothing is sent.
