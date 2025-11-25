# Asteroid Blaster

Asteroid Blaster is a 60 FPS, wave-based space shooter built with Python and pygame. Pilot your ship through ten escalating waves of asteroids, fighters, and a final boss while leveraging power-ups, accessibility options, and responsive audio/visual feedback.

## Requirements

- Python 3.8+
- `pygame` (install with `pip install -r requirements.txt`)

## Running the Game

```bash
python main.py
```

> Tip: On Windows you may need to use `py -3 main.py` if multiple Python versions are installed.

## Default Controls

| Action              | Keys                  |
|---------------------|-----------------------|
| Move                | WASD or Arrow Keys    |
| Fire                | Spacebar              |
| Activate Power-Up   | Left Shift            |
| Pause               | P                     |
| Menu                | Esc                   |
| Restart Wave        | R (after game over)   |

Controls, audio levels, and display accessibility options (high contrast, colorblind filters, UI scaling) can be remapped or adjusted at runtime via the in-game settings overlay (`F10`). Settings persist between sessions.

## Gameplay Notes

- Survive all 10 waves to defeat the boss asteroid.
- Destroy asteroids and enemy ships for points; earn extra lives every 1,000 points.
- Queue power-ups (Rapid Fire, Shield, Multi-Shot) by collecting drops, then activate them with the special key.
- The game provides immediate audiovisual feedback: muzzle flashes and laser audio on attack, plus red-screen flashes, screen shake, and damage sounds when hit.
