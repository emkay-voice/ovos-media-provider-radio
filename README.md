# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-media-provider-radio/main/icon.png' card_color='#283593' width='50' height='50' style='vertical-align:bottom'/> Radio stations

"Play P1": radio stations by their name, for OpenVoiceOS' media player. The stations come from *providers*, one small package for each
broadcaster or source, and from what you add yourself. Made for [Emkay](https://emkay.ai), works on any OpenVoiceOS.

This is an alpha.

## Examples

- "Play P1", "play KEXP"
- "Play the latest episode of Genstart", "play Genstart from the 23rd of December", "play Genstart from yesterday" – when a provider has recordings (DR, KEXP, Radio FRO, EBC, Rádio Câmara, ABC, Austria's free radios, ERR)

With [ovos-skill-radio](https://github.com/emkay-voice/ovos-skill-radio) you can also ask what is on, and when a programme is on. It uses the
stations here. You don't need it to hear them.

## Providers, and why there are any

A radio catalogue, like Radio Browser through
[ovos-media-provider-pyradios](https://github.com/OpenVoiceOS/ovos-media-provider-pyradios), knows thousands of stations by name and address. A
provider for this one is about a few, and knows them well: the names one says, the station's own address, its programmes for
ovos-skill-radio, and sometimes recordings. They work side by side, and a station that both find is there once.

**Each source has its own terms.** Few broadcasters publish their programmes as open data. Some say nothing about it, some
let you use them under conditions, some keep the rights. That is why every source is a small package of its own, and why
none of them is in this package. A provider with something to accept is **off until you turn it on**: the control panel shows
its terms first, and you judge yourself whether it is all right for you.

| Provider | Stations | |
|---|---|---|
| [ovos-radio-provider-dr](https://github.com/emkay-voice/ovos-radio-provider-dr) | Danmarks Radio, P1 to P8 | you turn it on yourself |
| [ovos-radio-provider-freeview](https://github.com/emkay-voice/ovos-radio-provider-freeview) | none of its own: programmes for the British and Irish stations you add | you turn it on yourself |
| [ovos-radio-provider-rnz](https://github.com/emkay-voice/ovos-radio-provider-rnz) | RNZ National and RNZ Concert, New Zealand | you turn it on yourself |
| [ovos-radio-provider-ebc](https://github.com/emkay-voice/ovos-radio-provider-ebc) | Rádio MEC and Rádio Nacional, Brazil | you turn it on yourself |
| [ovos-radio-provider-camara](https://github.com/emkay-voice/ovos-radio-provider-camara) | Rádio Câmara, the radio of Brazil's Chamber of Deputies | you turn it on yourself |
| [ovos-radio-provider-fro](https://github.com/emkay-voice/ovos-radio-provider-fro) | Radio FRO, the free radio of Linz, Austria | you turn it on yourself |
| [ovos-radio-provider-abc](https://github.com/emkay-voice/ovos-radio-provider-abc) | ABC, Australia: Radio National, triple j, Classic, NewsRadio and the local stations | you turn it on yourself |
| [ovos-radio-provider-freie-radios](https://github.com/emkay-voice/ovos-radio-provider-freie-radios) | Free radios in Austria: Radio AGORA, CR 94.4, Radio Helsinki (Graz), FREIRAD | you turn it on yourself |
| [ovos-radio-provider-err](https://github.com/emkay-voice/ovos-radio-provider-err) | ERR, Estonia: Vikerraadio, Raadio 2, Klassikaraadio, Raadio 4 and Raadio Tallinn | you turn it on yourself |
| [ovos-radio-provider-rtbf](https://github.com/emkay-voice/ovos-radio-provider-rtbf) | RTBF, Belgium: La Première, VivaCité, Musiq3, Classic 21 and Tipik, today only | you turn it on yourself |
| [ovos-radio-provider-rts](https://github.com/emkay-voice/ovos-radio-provider-rts) | RTS, Switzerland: RTS Première, Espace 2 and Option Musique, today only, and Couleur 3 | you turn it on yourself |
| [ovos-radio-provider-vatican](https://github.com/emkay-voice/ovos-radio-provider-vatican) | Vatican Radio in fourteen languages | you turn it on yourself |
| [ovos-radio-provider-romania](https://github.com/emkay-voice/ovos-radio-provider-romania) | Radio România: Actualități with its programmes, Cultural, Muzical, Antena Satelor and more without | you turn it on yourself |
| [ovos-radio-provider-kexp](https://github.com/emkay-voice/ovos-radio-provider-kexp) | KEXP, Seattle | you turn it on yourself |

The control panel offers the ones for your country that you don't have, and ovos-skill-radio, each with a button that fetches it
(ovos-control-panel 0.0.1a124 or newer). Nothing is fetched by itself, and a provider's terms still come before it is turned on.

To make one: [docs/providers.md](https://github.com/emkay-voice/ovos-media-provider-radio/blob/main/docs/providers.md).

## Your own stations and your own guide

In the control panel, under *Library → Radio*, your stations are at the top: those you have added, and the main ones of the providers you
have turned on. They are what [ovos-skill-radio](https://github.com/emkay-voice/ovos-skill-radio) tells about.

- **Find a station:** one search looks in your providers and at [radio-browser.info](https://www.radio-browser.info). Those marked *with
  programmes* come first. Regional stations, such as DR's P4 and P5, are found here.
- **Suggestions:** a provider that knows programmes but not addresses suggests a few stations when you turn it on. *Add* finds the address at
  radio-browser.info, only among stations from the provider's countries.
- **Add one by its address**, or a list of them (M3U), under *Advanced*.
- **Your own radio guide:** the address of an XMLTV file. The stations in it are matched by name.

A station of your own with the same name as one in a guide, "P1" or "DR P1", gets its programmes. A provider can also lend
programmes to the stations you add from its country: a station found at Radio Browser says where it is from, so P1 is never taken for
another country's P1.

## Try them all

[tools/radiotest.sh](tools/radiotest.sh) says *play …* for every station you have turned on, one after another, in
[Emkay Terminal](https://github.com/emkay-voice/terminal), and writes down which ones played, how fast, and what took the sentence. With `ear`
you listen, and press Enter when you hear it. How to fetch it stands in its first lines.

## Without the control panel

The settings are in `~/.config/mycroft/media_providers/radio.json`:

| Setting | Default | What it does |
|---|---|---|
| `own` | `[]` | Your own stations: `{"id": …, "name": …, "url": …}`. `id` is a short name of your own, different for each, `name` is what you say, and `url` is the stream's address. Add `"country": "GB"` when the station is from another country than your device, and `"logo": "https://…"` for a logo of your own choice |
| `xmltv` | `""` | The address of your own radio guide (XMLTV), starting with `https://` |
| `shown` | `{}` | Which of the providers' stations are among yours, where you want something else than the start: `{"dr/p4kbh": true}`, with the provider's name and the station's |
| `off` | `[]` | Providers that are turned off, by name |
| `accepted` | `[]` | Providers with terms that you have read and accept, by name. They are off until they stand here |
| `providers` | `{}` | Each provider's own settings, by its name. None of ours has any |

For example, a station of your own:

```json
{
  "own": [
    {
      "id": "garden-radio",
      "name": "Garden Radio",
      "url": "https://radio.example.org/garden.mp3"
    }
  ]
}
```

Make the file if it isn't there. If it is, add your line inside its `{ }` and keep the rest. Restart OpenVoiceOS afterwards.

**Providers.** All of ours have something to accept first, so how to turn one on stands in its own README, next to the terms:
[dr](https://github.com/emkay-voice/ovos-radio-provider-dr#without-the-control-panel),
[freeview](https://github.com/emkay-voice/ovos-radio-provider-freeview#without-the-control-panel),
[rnz](https://github.com/emkay-voice/ovos-radio-provider-rnz#without-the-control-panel),
[ebc](https://github.com/emkay-voice/ovos-radio-provider-ebc#without-the-control-panel),
[camara](https://github.com/emkay-voice/ovos-radio-provider-camara#without-the-control-panel),
[fro](https://github.com/emkay-voice/ovos-radio-provider-fro#without-the-control-panel),
[abc](https://github.com/emkay-voice/ovos-radio-provider-abc#without-the-control-panel),
[freie-radios](https://github.com/emkay-voice/ovos-radio-provider-freie-radios#without-the-control-panel),
[err](https://github.com/emkay-voice/ovos-radio-provider-err#without-the-control-panel),
[rtbf](https://github.com/emkay-voice/ovos-radio-provider-rtbf#without-the-control-panel),
[rts](https://github.com/emkay-voice/ovos-radio-provider-rts#without-the-control-panel),
[vatican](https://github.com/emkay-voice/ovos-radio-provider-vatican#without-the-control-panel),
[romania](https://github.com/emkay-voice/ovos-radio-provider-romania#without-the-control-panel) and
[kexp](https://github.com/emkay-voice/ovos-radio-provider-kexp#without-the-control-panel). One without terms is on when it is
installed: write its name in `off` to turn it off.

**To turn it off,** write this in `~/.config/mycroft/mycroft.conf` and restart OpenVoiceOS
(`radio-recordings` is turned off the same way):

```json
{
  "media_providers": {
    "radio": {
      "enabled": false
    }
  }
}
```

## How it works

Every station of a provider that is on, and every one of your own, can be played by its name, also those that are not among yours in the
control panel. Any other station is the catalogues' to find, when you have one of them. Say the name in full: "play BBC Radio 4", not "play
BBC 4".

The package has two media providers (`opm.media.provider`) for OpenVoiceOS' OCP pipeline: `radio` for the stations, and `radio-recordings`
for "the latest episode of …". They answer in [mediavocab](https://github.com/TigreGotico/mediavocab). "Play the radio", with no station
named, is [My radio](https://github.com/emkay-voice/ovos-media-provider-my-radio)'s, and that remembers the stations found here (0.1.2 or newer).

"Play P1 in the living room" is found here too, when ovos-skill-radio is installed: it knows the house's speakers.

In a browser (Emkay), where there is no messagebus to connect to, the host gives it its bus with
`ovos_media_provider_radio.attach(bus)`. The bus messages are in
[docs/bus.yaml](https://github.com/emkay-voice/ovos-media-provider-radio/blob/main/docs/bus.yaml).

## Privacy

A station you hear sees the device's internet address, and so does the site with its logo, when the player shows one. A search in the control panel sends the name you typed to radio-browser.info. When you
ask for the latest episode of something, or the one from a day, that is looked up at the source. When Emkay keeps to the device ("local only"), nothing is
found or played.

## Languages

ca-ES, da-DK, de-DE, en-US, es-ES, eu-ES, fr-FR, gl-ES, it-IT, nb-NO, nl-NL, pt-BR, pt-PT, sv-SE. Everything except English and Danish
is machine translated and not checked by native speakers – corrections are very welcome.

## Category

**Music**

## Tags

#radio #music #ocp #emkay

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-media-provider-radio/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained by Andreas Lorensen. That is the package; the
names and what is sent belong to the stations.
