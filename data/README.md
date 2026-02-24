# Data
This directory contains files with data from EA FC 2025 for all players (both men and women) in the game.  There is then also some files containing more details about some of the data categories and fields.

# Description of data files
There are 4 data files held in this directory:
- *all_players.csv*: A CSV file containing all the players in EA FC 2025 and their ratings and stats across a host of categories.  It also contains a link to their stats page online, although this will then contain data about their latest stats from the current version of the game and so won't quite tally to the figures in the CSV file.  For now the figures in the CSV file should be the ones to use

- *attribute_details_data.json*: A JSON file with details about the different attributes referred to in the CSV file.  Each attribute title should match to a column in the CSV file and provide more details about what this means

- *playstyle_details_data.json*: A JSON file describing the different playstyles a player can have.

- *position_details.data.json*: A JSON file describing the different positions a player can play at.