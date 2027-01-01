# Emergent-ecosystem
A small artificial-life simulation in Python and pygame. Cells search for food, reproduce, and pass mutated traits to their offspring. Over many generations, selection shapes the population.

Overview

My pen lines become walls. The cells hunt for food, breed, pass on mutated
speed and vision, and follow each other's scent. No rule tells them to build
anything, yet their trails join into webs like those of slime mold. In my
first map, some cells started inside the hatching of the mountains and lit
them from within.

<img width="666" height="372" alt="ink_drawn_map_experiment1" src="https://github.com/user-attachments/assets/6e6b2add-0d29-4854-b0f5-2a4659f0f754" />



The starting population (300 cells), starting energy (100), reproduction threshold (150), and food energy (50) are set in the code and can be changed there.

Roadmap
 Energy costs for speed and vision, so traits trade off against each other instead of only growing
 Average gene values logged over time, with a plot
 A fading trail layer (NumPy) that cells leave behind and can sense, inspired by slime-mold simulations
 Food that spawns in patches, so trails carry useful information
 Experiment: compare gene evolution with the trail enabled and disabled
Inspiration
Sebastian Lague, Coding Adventure: Ant and Slime Simulations: pheromone trails and agent-based pattern formation
Brainxyz, Create a Life from a Simple Rule: emergent behavior from simple interaction rules


