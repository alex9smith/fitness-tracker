# 003 Sports

## Considerations

The app has to cover cycling and running, and make it easy to add more. Sports mostly share everything: a time, a distance, a recording and a map.
Comparing them makes little sense though. 50 km on a bike and 50 km on foot are very different, so adding them up says nothing.

## Design

Everything is an activity, in one table, with the name of its sport. `api/app/sports.py` lists the sports and how each one differs, such as what Garmin calls it. `frontend/src/services/sports.js` does the same for what people see, such as whether to show speed or pace.
Other code asks those lists instead of checking for a sport by name.

- Goals, stats and streaks are for one sport at a time. The timeline and heatmap can show them all.
- Each sport says what wears out while doing it, such as a bike or shoes. Treadmill runs count for shoes, but indoor rides don't count for a bike, because they're often on one that stays there.
- The database accepts any sport, so adding one needs no migration. The API only accepts those in the list.
- The import from Garmin remembers how far it got for each sport. A sport it has no place for starts from the beginning, so a new one gets its history too.

### Which sport it is

Garmin Connect's answer wins over what's in the file, because people can correct it there. FIT files always say, and GPX and TCX files sometimes do. When a file doesn't, the user chooses at the upload. It can also be changed later.
