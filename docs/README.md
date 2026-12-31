# Documents

- [Adapter contract](adapter-contract.md): the HTTP API between the NMOS node and the adapter that
  runs the audio.
- [Clock modes](clock-modes.md): how the sender follows PTP, and what strict and fallback mode do
  when it is lost.
- [Packet times](packet-times.md): what AES67, ST 2110-30 and NMOS say about each packet time.
- [Standards](standards.md): what the gateway implements of each standard, and what it doesn't
  claim.
- [Appliance image](appliance-image.md): the SD card image, its access point, accounts, firewall
  and reset.
- [Settings page spec](settings-page.md): every view, field, status line and server rule of the
  settings page.
- [Analog output driver](analog-driver.md): why the Pi 4 needs a patched `snd-bcm2835`, and what
  the patch does.
- [Roadmap](roadmap.md): the known gaps and the open board tests, with the reason for each.

The design guidelines of the settings page are in [`setup/DESIGN.md`](../setup/DESIGN.md), and the
offline tests in [`tests/README.md`](../tests/README.md). [`history/`](history/README.md) holds the
records of how the project was planned and reviewed.
