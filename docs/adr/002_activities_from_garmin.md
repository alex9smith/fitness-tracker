# 002 Activities from Garmin

## Considerations

A Garmin watch or bike computer uploads each activity to Garmin Connect, through a phone or Wi-Fi. It can't send activities anywhere else, so the app has to get them from there.

- **Garmin's Activity API** can tell an app about new activities, but it's for businesses.
- **Garmin's Personal API** is official and free, and gives out original FIT files. Anyone can make a key for their own data. It can't tell the app about a new activity.
- **Unofficial libraries** log in with the user's Garmin password. Garmin has blocked them before.
- **Strava's API** needs whoever hosts the app to pay for a subscription, and doesn't give out original files.

## Design

Each user adds their own key for the Personal API. The app asks Garmin for new activities every 30 minutes, and when the user chooses **Update now**.

Garmin says the Personal API isn't for commercial applications that serve many people. It doesn't say whether a few people can use their own keys in one app that isn't commercial, so each user should read the terms that Garmin shows when they make a key.

Everything that depends on how the API works is in `garmin/client.py`. Uploading FIT files doesn't use it, so that still works if the API changes or goes away.

### Keys

Keys are encrypted with `SECRET_KEY`, so a copy of the database isn't enough to use them. They are never logged or sent to the browser.
Garmin keys last a year at most. The app can't find out when one ends, so it asks the user, and starts reminding them 14 days before.

### Finding activities

Each sync looks at the last 30 days, because a device can upload an activity long after it happened. It only downloads activities it doesn't have.
The app knows some sports (see [003](003_sports.md)), and asks for each one separately.
The first sync then works through older activities, a page at a time, and carries on from the same place if it's interrupted.

- An activity is known by its Garmin ID, and by the device and time in its file. An activity that was uploaded by hand isn't added again.
- Changes made in the app are kept. Changes made later in Garmin Connect aren't picked up.
- The IDs of deleted activities are kept, so that they don't come back.
- If an activity has no file, or one that can't be read, Garmin's summary is used. It has no map or charts.

### Running it

The sync runs inside the web server. It knows in memory which syncs are running, which is another reason for the server to be one process.
FIT files are read in a separate process, one at a time, so that the site stays responsive.

Requests are at least a second apart. If Garmin says there have been too many, that user's sync stops for as long as Garmin asks.
