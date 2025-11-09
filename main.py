import osmnx as ox
import folium

# Define the start and end points (latitude, longitude)
start_point = (40.748817, -73.985428)  # Empire State Building, New York
end_point = (40.7831, -73.9712)       # Central Park, New York

# Download the street network for the area
# The 'place' can be a city, county, etc. OSMnx will handle the bounding box.
graph = ox.graph_from_place("Manhattan, New York City, New York, USA", network_type="drive")

# Find the nearest network nodes to the start and end points
start_node = ox.nearest_nodes(graph, X=start_point[1], Y=start_point[0])
end_node = ox.nearest_nodes(graph, X=end_point[1], Y=end_point[0])

# Calculate the shortest path between the two nodes
route = ox.shortest_path(graph, start_node, end_node, weight="length")
import pdb; pdb.set_trace()
# Plot the route on an interactive map using Folium. [1]
# This function returns a folium.Map object.
route_map = ox.plot_graph_route(graph, route)

# Add markers for the start and end points
folium.Marker(
    location=start_point,
    popup="Start Point",
    icon=folium.Icon(color='green')
).add_to(route_map)

folium.Marker(
    location=end_point,
    popup="End Point",
    icon=folium.Icon(color='red')
).add_to(route_map)


# Save the map to an HTML file
route_map.save("route.html")

print("Route map has been saved to route.html")
