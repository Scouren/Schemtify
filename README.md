# Schemtify

479 themes for Schemify, from Spicetify: all 116 of
[spicetify-themes](https://github.com/spicetify/spicetify-themes), and 363 more that the community
made for it. Catppuccin, Nord, Dracula, Gruvbox, Tokyo Night, Rosé Pine, Kanagawa, Everforest and
the rest colour the window, its dialogs and the drawing.

![Twelve of the themes, each on the same schematic](themes.png)

## Pick one

**View, Theme…** lists them all. Type a part of a name; Enter or a click tries one on, and the list
stays open for the next. Schemify remembers the last one. [Every theme](GALLERY.md) has its picture.

To set it in your config instead:

```lua
schemify.opt.theme = "catppuccin-mocha"
```

## Change one

A theme is a short table of colours, `config/themes/<name>.lua`. Copy one, change its colours, and
load your copy from a folder of your own as a theme package.

## How they are made

`tools/port.py` reads the colour files named in `sources.tsv` and writes every theme. A colour that
would be hard to read is moved toward white or black just far enough: text has a contrast of 4.5 to 1
or more, nets and symbols 3.2 to 1.

## Permissions

None. A theme is colours, and nothing in it runs.

## Licence

MIT. The colours belong to the people who made them, under the licences in
[LICENSES.md](LICENSES.md). Themes without a licence, or under the GPL, are not here.
