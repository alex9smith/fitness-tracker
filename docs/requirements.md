## Functional requirements

1. Rides and runs recorded on a Garmin watch or bike computer arrive without doing anything afterwards
2. Can upload a FIT, GPX or TCX file, or add an activity by hand, including indoor ones and ones on a planned route. Connecting to Garmin is optional
3. Can see a timeline of activities, or of one sport
4. Can see an activity on a map, with its speed or pace, elevation and heart rate
5. Can set weekly, monthly and yearly goals for each sport, for the number of sessions and the distance, and see progress towards them
6. Can see totals, records and streaks for each sport
7. Can see the time in each heart rate zone
8. Can see everywhere they've been on one map
9. Can see how far each bike and its parts have gone, and what needs maintenance
10. Can save a home address, by searching for it or choosing it on a map
11. Can plan a route by choosing points on a map, see its distance and elevation, save it, and download it as GPX
12. Can download all their data
13. Can go on a phone's home screen and open like an app
14. Several people can use one installation, and each only sees their own activities and goals

### Future features

- More sports
- Distance for running shoes, like for bikes
- Import from exercise bikes
- Opt-in sharing, hiding the start and end of routes
- Push notifications for a met goal, maintenance, or an expiring Garmin key
- Weather

## NFRs

1. Anyone can host it, with Docker and Cloudflare Access
2. No paid services. Anything from another service can be replaced by a self-hosted one, or is optional
3. Works on a phone
4. Another sport can be added without changing the database
