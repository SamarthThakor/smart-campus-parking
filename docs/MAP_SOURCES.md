# LIU Post map sources and limitations

Geometry was retrieved on December 1, 2026 from the OpenStreetMap API, bbox `-73.605,40.812,-73.580,40.826`, and clipped for display to the central campus. The self-hosted derived dataset is `app/static/campus-map.json`, offered under ODbL 1.0: https://opendatacommons.org/licenses/odbl/1-0/ . Attribution: OpenStreetMap contributors, https://www.openstreetmap.org/copyright . Source endpoint: https://api.openstreetmap.org/api/0.6/map . No map tile service, paid API, tracking or per-view external request is used.

Official campus reference: https://www.liu.edu/post/map . The university map image was not copied or redistributed. OpenStreetMap names include B. Davis Schwartz Memorial Library, Humanities Hall and Hillwood Commons, which are also listed by LIU.

Demo assignment (not official lot names, permit restrictions or measured capacity):

| App lot | OSM parking way | Approximate landmark |
|---|---|---|
| Lot A | https://www.openstreetmap.org/way/590911769 | South of Hillwood Commons |
| Lot B | https://www.openstreetmap.org/way/590911777 | Near B. Davis Schwartz Library |
| Lot C | https://www.openstreetmap.org/way/590911773 | East of Hillwood Commons |
| Staff Parking A | https://www.openstreetmap.org/way/590911778 | North campus parking |
| Lot D | https://www.openstreetmap.org/way/590911775 | Southwest of Hillwood Commons |
| Staff Parking B | https://www.openstreetmap.org/way/590911780 | Northeast campus parking |

Positions are arithmetic centers of the mapped polygon vertices. They are for orientation, not turn-by-turn navigation. Existing database latitude/longitude fields remain legacy demo values; the map uses the explicitly sourced display coordinates in this dataset. Recommendations still use the stored illustrative walking estimates, not geodesic routing.

Availability is the current administrator-maintained project database value. Fifteen-second polling is near-real-time delivery of those reports, not measured physical occupancy. Each lot shows the original report time separately from the latest fetch time. Historical reports can be old even when the server is connected. Hidden tabs pause polling; network failures preserve and mark last-known values.

The MS6 catalog adds Humanities Hall (OSM way 590272188) and Hillwood Commons
(way 590272192). The new points are averages of the corresponding mapped
footprint vertices. The lot-to-building walking times are illustrative course
data. At 24 hours a count expires and cannot support a recommendation.

The directions button opens [Google Maps directions](https://developers.google.com/maps/documentation/urls/get-started)
at the selected or recommended lot's approximate coordinates. The app passes
only the destination and travel mode. Google Maps handles the route.
