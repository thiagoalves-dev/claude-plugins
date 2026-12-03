# Slack

Source id: `slack:<channel id>:<message ts>` (canvases: `slack:canvas:<id>`). URL: the message's
permalink.

## Find

Search messages and canvases after `since` that share meeting notes: "meeting notes", "notes from",
"recap", "minutes", "action items", a shared notes doc or transcript. Include the channels and DMs
the person is in. A short reaction ("thanks for the notes") is not notes; the message or thread that
holds them is.

## Read

Read the message with its thread (and the canvas, when it is one). The meeting's title and date come
from the content. Action items written as "@person will …" become "Person: …".
