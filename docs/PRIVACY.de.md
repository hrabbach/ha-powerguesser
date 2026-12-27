# Datenschutz und Datenverwendung

Dieses Dokument ist eine Übersetzung zur Orientierung; maßgeblich ist die englische Fassung ([PRIVACY.md](PRIVACY.md)). Bei Abweichungen gilt der englische Text.

Es erklärt, was mit den Daten geschieht, wenn eine Profildatei mit dem PowerGuesser-Projekt geteilt wird. Das Hochladen ist freiwillig und standardmäßig aus. Es hat eine eigene Einwilligung auf dem Reiter **Teilen** des PowerGuesser-Panels, getrennt von der Einwilligung für den Sprachmodell-Endpunkt (LLM), den das Lernen verwendet (siehe [Konfiguration](CONFIGURATION.md)). Das Erstellen, Ansehen und Herunterladen der Profildatei sendet nie etwas. Ohne die Upload-Einwilligung wird nichts hochgeladen, und mit ihrem Widerruf endet das Hochladen.

## Wer verantwortlich ist

Verantwortlich für die hochgeladenen Daten ist der Betreiber des PowerGuesser-Projekts:

- Name: rabbIT systems UG (haftungsbeschränkt)
- Postanschrift: Untere Benrather Straße 25, 42697 Solingen, Deutschland
- Geschäftsführer: Holger Rabbach
- Registergericht: Wuppertal, HRB 27064
- Kontakt (Funktionspostfach, auch für Anträge auf Entfernung): info@rabbit-systems.com

Es wurde kein Datenschutzbeauftragter benannt.

## Was erhoben wird

**Die Profildatei.** Das ist die Datei, die der Reiter Teilen erstellt und in seiner Vorschau beschreibt. Hochgeladen werden genau die Bytes, die auf diesem Reiter heruntergeladen werden können. Sie enthält:

- Signaturen und Fingerabdrücke der Geräte und Kandidaten, jeweils mit einer Kategorie;
- Leistungsverläufe und Aufnahmen, mit Zeiten relativ zum Beginn jedes Laufs;
- Validierungsergebnisse;
- die lokale Tagesstunde (0 bis 23), zu der jeder Lauf begann, und die Verteilung der Läufe eines Geräts auf die 24 Stunden und die 7 Wochentage;
- bei konfigurierter Leistung je Phase die elektrische Phase, auf der eine Last überwiegend liegt.

Das Dateiformat selbst bleibt unverändert. Seit 0.9.0 wird der Phasenanteil eines gelernten Zustands jedoch über den gesamten Einschaltvorgang statt über dessen erste Messung gelesen; Phasenanteile in Dateien, die vor und nach 0.9.0 hochgeladen wurden, werden daher unterschiedlich gelesen.

Die Datei enthält keine Namen, keine Entitäts-IDs, keinen Standort, keine Zeitzone, keine Datumsangaben und keine Ihrer Solar-, Netz- oder Batterie-Reihen.

**Das Zeitmuster macht die Datei leichter einem Haushalt zuordenbar.** Die lokale Tagesstunde und die Verteilung der Läufe auf die 24 Stunden und die 7 Wochentage zeigen, wann ein Haushalt seine Geräte nutzt. Die Datei hat keine Datumsangaben, keinen Wochentag je Lauf und keine Zeitzone, aber das Muster selbst kann dennoch erkannt werden. Der Reiter Teilen weist neben dem Dateiinhalt darauf hin.

**Das Leistungsfenster (nur wenn es eingeschaltet wird).** Das Leistungsfenster ist eine eigene Einstellung und standardmäßig aus. Ist es an, enthält die Datei zusätzlich einen Abschnitt der letzten 28 Tage der Gesamtleistung des Hauses und des Teils, den PowerGuesser nicht erklären kann, als Mittelwerte von mindestens 5 Minuten mit Zeiten relativ zum Beginn des Abschnitts. Es gibt keine Datums- oder Uhrzeitangaben, aber der Tagesverlauf, etwa wann ein Haus leer steht oder wann die Sonne aufgeht, lässt sich aus den Werten weiterhin ablesen. Für das Hochladen ist zusätzlich die eigene Upload-Einwilligung nötig: Die Einstellung Leistungsfenster selbst sendet nichts.

**Bei jedem Hochladen zusätzlich, außerhalb der Datei.**

- Eine zufällige Freigabe-ID. Sie entsteht bei der Upload-Einwilligung, ist weder aus der Home-Assistant-Instanz noch aus einem Gerät abgeleitet, und bei einer erneuten Einwilligung entsteht eine neue. Der Reiter Teilen zeigt nur ihre ersten 8 Zeichen.
- Die SHA-256-Prüfsumme der Datei.
- Die Version des Dateiformats.
- Ein fester User-Agent, `PowerGuesser`, ohne Versionsnummer.

Diese Angaben werden als Request-Header gesendet (`X-PG-Install`, `X-PG-Sha256`, `X-PG-Schema` und `User-Agent`); sie sind nicht Teil der Datei.

**Was bestätigt wird.** Für die Einwilligung wird ein Kästchen angekreuzt: Man ist berechtigt, die Daten dieses Haushalts zu teilen, und andere Bewohner sind informiert.

## Zweck

Verbesserung der Geräteerkennung von PowerGuesser, einschließlich des Trainings von Modellen. Sonst nichts.

## Rechtsgrundlage

Die Einwilligung (Art. 6 Abs. 1 lit. a DSGVO). Die Bereitstellung der Daten ist freiwillig, und PowerGuesser funktioniert ohne sie genauso. Die Einwilligung kann jederzeit auf dem Reiter Teilen mit einer einzigen Aktion widerrufen werden. Der Widerruf beendet jedes Hochladen und entfernt die Freigabe-ID vom Gerät. Die Verarbeitung, die vor dem Widerruf stattgefunden hat, bleibt davon unberührt.

## Empfänger und Speicherung

Die Datei wird über HTTPS an den PowerGuesser-Sammelserver unter collect.powerguesser.rabbit-systems.com gesendet, betrieben vom Verantwortlichen, und an keine andere Stelle. Dateien werden privat gespeichert und nie roh veröffentlicht. Der Zugriff auf die gespeicherten Dateien ist auf den Verantwortlichen beschränkt.

Gehostet in: Deutschland, bei OVH (Europäische Union).

Die Daten werden nicht in Länder außerhalb der Europäischen Union übermittelt.

## Verbindungsdaten

Die Anwendung des Sammelservers protokolliert keine IP-Adressen. Der vorgeschaltete Reverse-Proxy speichert IP-Adressen höchstens 5 Tage zur Missbrauchsabwehr und löscht sie dann automatisch.

Zur Missbrauchsabwehr zählt die Anwendung außerdem Anfragen je Netz, anhand der ersten 24 Bit einer IPv4-Adresse oder der ersten 48 Bit einer IPv6-Adresse, wie der Proxy sie weitergibt. Sie verwendet dafür einen gesalzenen Einweg-Hash, der nur im Arbeitsspeicher liegt. Das Salz wird alle 24 Stunden ersetzt, und nichts davon wird auf die Festplatte geschrieben.

## Speicherdauer

Jede Datei wird 24 Monate nach Eingang automatisch gelöscht. Bereits damit trainierte Modelle bleiben davon unberührt. Der Server zählt 730 Tage und führt die Löschung täglich aus.

Ein neues Hochladen mit derselben Freigabe-ID ersetzt die vorherige Datei. Wer widerruft und erneut einwilligt, erhält eine neue Freigabe-ID; die unter der alten ID empfangenen Dateien bleiben bis zum Ablauf gespeichert, es sei denn, ihre Entfernung wird beantragt.

## Entfernung auf Anfrage

Dateien lassen sich nicht über dieses Panel löschen. Die Entfernung kann per E-Mail an info@rabbit-systems.com beantragt werden, unter Angabe der ersten 8 Zeichen der Freigabe-ID. Nach dem Widerruf der Einwilligung zeigt dieses Gerät die ID nicht mehr an; sie daher vorher notieren, falls eine Entfernung gewünscht sein könnte. Ohne Antrag bleiben die Dateien bis zum Ablauf gespeichert.

Der Verantwortliche löscht jede gespeicherte Datei, deren Freigabe-ID mit diesen 8 Zeichen beginnt. Über die ersten 8 Zeichen werden die Dateien gefunden; ohne sie sind die Dateien nicht auffindbar.

## Ihre Rechte

Die Einwilligung kann jederzeit auf dem Reiter Teilen widerrufen werden. Beim Verantwortlichen kann per E-Mail an info@rabbit-systems.com Auskunft über die unter der Freigabe-ID gespeicherten Daten verlangt werden, unter Angabe der ersten 8 Zeichen der Freigabe-ID, und die Entfernung kann wie oben beschrieben beantragt werden. Eine Beschwerde bei einer Datenschutz-Aufsichtsbehörde ist möglich, zum Beispiel in dem Mitgliedstaat, in dem man wohnt oder arbeitet.

Es gibt keine automatisierte Entscheidungsfindung auf Grundlage der Daten.

## Änderungen an diesem Dokument

Ändern sich der Zweck, der Empfänger, die Speicherdauer, das Hosting, der Verantwortliche, die Arten der Daten oder die Aussage zur Entfernung, fragt der Reiter Teilen erneut nach der Einwilligung, bevor etwas weiter gesendet wird. Bis zur erneuten Einwilligung wird nichts gesendet.
