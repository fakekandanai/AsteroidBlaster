from __future__ import annotations

import json
import math
import random
from array import array
from pathlib import Path
from typing import Dict, List

import pygame

from game import (
    DEFAULT_KEYMAP,
    ALTERNATE_KEYMAP,
    Player,
    Projectile,
    Asteroid,
    EnemyShip,
    BossAsteroid,
    EnemyBullet,
    PowerUpPickup,
    HUD,
    OverlayRenderer,
    SettingsState,
    build_palette,
    EffectManager,
)


BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "settings.json"
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60


DEFAULT_SETTINGS = {
    "keymap": DEFAULT_KEYMAP,
    "audio": {"music": 0.4, "sfx": 0.7, "music_mute": False, "sfx_mute": False},
    "display": {"high_contrast": False, "colorblind": "none", "ui_scale": "medium"},
}


def load_settings() -> Dict:
    defaults = json.loads(json.dumps(DEFAULT_SETTINGS))
    if SETTINGS_FILE.exists():
        try:
            data = json.loads(SETTINGS_FILE.read_text())
            defaults["keymap"].update({k: int(v) for k, v in data.get("keymap", {}).items()})
            defaults["audio"].update(data.get("audio", {}))
            defaults["display"].update(data.get("display", {}))
            return defaults
        except json.JSONDecodeError:
            pass
    return defaults


def save_settings(settings: Dict):
    SETTINGS_FILE.write_text(json.dumps(settings, indent=2))


class AudioSystem:
    def __init__(self, config: Dict[str, float | bool]):
        self.mixer_ready = False
        try:
            pygame.mixer.pre_init(44100, -16, 1, 512)
            pygame.mixer.init()
            self.mixer_ready = True
        except pygame.error:
            print("Audio disabled: mixer init failed")
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.music_channel = pygame.mixer.Channel(0) if self.mixer_ready else None
        self.effects_channel = pygame.mixer.Channel(1) if self.mixer_ready else None
        self._build_sounds()
        self.music_volume = float(config.get("music", 0.4))
        self.sfx_volume = float(config.get("sfx", 0.7))
        self.mutes = {"music": config.get("music_mute", False), "sfx": config.get("sfx_mute", False)}
        self.apply_volumes()
        self.play_music()

    def _tone(self, freq: float, duration: float, volume: float = 0.5) -> pygame.mixer.Sound | None:
        if not self.mixer_ready:
            return None
        sample_rate = 44100
        total_samples = int(sample_rate * duration)
        buf = array("h")
        for i in range(total_samples):
            value = int(math.sin(2 * math.pi * freq * (i / sample_rate)) * volume * 32767)
            buf.append(value)
        return pygame.mixer.Sound(buffer=buf)

    def _noise_burst(self, duration: float = 0.3, volume: float = 0.5) -> pygame.mixer.Sound | None:
        if not self.mixer_ready:
            return None
        sample_rate = 44100
        total_samples = int(sample_rate * duration)
        buf = array("h")
        for _ in range(total_samples):
            value = int(random.uniform(-1, 1) * volume * 32767)
            buf.append(value)
        return pygame.mixer.Sound(buffer=buf)

    def _build_sounds(self):
        if not self.mixer_ready:
            return
        tones = {
            "laser": self._tone(880, 0.15, 0.3),
            "explosion": self._noise_burst(0.4, 0.4),
            "powerup": self._tone(660, 0.25, 0.4),
            "damage": self._tone(220, 0.35, 0.5),
            "shield": self._tone(520, 0.4, 0.3),
            "music_loop": self._tone(180, 2.5, 0.15),
        }
        for name, sound in tones.items():
            if sound:
                self.sounds[name] = sound

    def apply_volumes(self):
        if not self.mixer_ready:
            return
        music_volume = 0 if self.mutes["music"] else self.music_volume
        sfx_volume = 0 if self.mutes["sfx"] else self.sfx_volume
        music_sound = self.sounds.get("music_loop")
        if music_sound:
            music_sound.set_volume(music_volume)
        for key, sound in self.sounds.items():
            if key == "music_loop" or sound is None:
                continue
            sound.set_volume(sfx_volume)

    def play_music(self):
        if not self.mixer_ready or not self.music_channel:
            return
        music = self.sounds.get("music_loop")
        if music and not self.music_channel.get_busy():
            self.music_channel.play(music, loops=-1, fade_ms=1000)

    def play(self, name: str):
        if not self.mixer_ready:
            return
        sound = self.sounds.get(name)
        if not sound:
            return
        channel = self.effects_channel or pygame.mixer.find_channel(True)
        if channel:
            channel.play(sound)

    def update_config(self, audio_cfg: Dict[str, float | bool]):
        self.music_volume = float(audio_cfg.get("music", self.music_volume))
        self.sfx_volume = float(audio_cfg.get("sfx", self.sfx_volume))
        self.mutes["music"] = bool(audio_cfg.get("music_mute", self.mutes["music"]))
        self.mutes["sfx"] = bool(audio_cfg.get("sfx_mute", self.mutes["sfx"]))
        self.apply_volumes()
        self.play_music()


class Starfield:
    def __init__(self, width: int, height: int, count: int = 120):
        self.width = width
        self.height = height
        self.stars = [
            [random.uniform(0, width), random.uniform(0, height), random.uniform(30, 120)]
            for _ in range(count)
        ]

    def update(self, dt: float):
        for star in self.stars:
            star[1] += star[2] * dt
            if star[1] > self.height:
                star[0] = random.uniform(0, self.width)
                star[1] = 0
                star[2] = random.uniform(30, 120)

    def draw(self, surface: pygame.Surface, color: tuple[int, int, int]):
        for x, y, speed in self.stars:
            brightness = min(255, int(120 + speed))
            pygame.draw.circle(surface, (color[0], color[1], brightness), (int(x), int(y)), 1)


class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Asteroid Blaster")
        self.clock = pygame.time.Clock()
        self.screen_rect = self.screen.get_rect()
        self.settings = load_settings()
        self.keymap = self.settings["keymap"].copy()
        self.settings_state = SettingsState()
        self.hud = HUD(self.settings["display"].get("ui_scale", "medium"))
        self.overlay = OverlayRenderer()
        self.starfield = Starfield(SCREEN_WIDTH, SCREEN_HEIGHT)
        self.audio = AudioSystem(self.settings["audio"])
        self.effects = EffectManager()
        self.palette = build_palette(
            self.settings["display"].get("high_contrast", False),
            self.settings["display"].get("colorblind", "none"),
        )
        self.font_large = pygame.font.SysFont("consolas", 48, bold=True)
        self.font_medium = pygame.font.SysFont("consolas", 32, bold=True)
        self.state = "menu"
        self.state_before_settings: str | None = None
        self.total_time = 0.0
        self.reset_game(full_reset=True)

    def reset_game(self, full_reset: bool = False):
        self.player = Player((SCREEN_WIDTH / 2, SCREEN_HEIGHT * 0.8), self.palette)
        self.projectiles: List[Projectile] = []
        self.enemy_bullets: List[EnemyBullet] = []
        self.asteroids: List[Asteroid] = []
        self.enemy_ships: List[EnemyShip] = []
        self.powerups: List[PowerUpPickup] = []
        self.boss: BossAsteroid | None = None
        if full_reset:
            self.wave = 1
            self.score = 0
        self.lives = 3
        self.next_extra_life_score = ((self.score // 1000) + 1) * 1000
        self.wave_cooldown = 2.0
        self.survival_timer = 0.0
        self.spawn_wave(self.wave)

    def spawn_wave(self, number: int):
        self.asteroids.clear()
        self.enemy_ships.clear()
        self.enemy_bullets.clear()
        self.powerups.clear()
        self.boss = None
        base_count = min(4 + number, 12)
        speed_scale = 1.0 + number * 0.05
        for _ in range(base_count):
            pos = (random.uniform(0, SCREEN_WIDTH), random.uniform(-120, 0))
            asteroid = Asteroid(pos, "large" if number < 4 else random.choice(["large", "medium"]))
            asteroid.velocity *= speed_scale
            self.asteroids.append(asteroid)
        if number >= 4 and number < 10:
            for _ in range(min(1 + number // 3, 4)):
                spawn_x = random.choice([0, SCREEN_WIDTH])
                spawn_y = random.uniform(80, SCREEN_HEIGHT / 2)
                ship = EnemyShip((spawn_x, spawn_y))
                ship.velocity *= speed_scale
                self.enemy_ships.append(ship)
        if number == 10:
            self.boss = BossAsteroid((SCREEN_WIDTH / 2, 200))

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000
            self.total_time += dt
            running = self.handle_events()
            if not running:
                break
            if self.state == "running":
                self.update(dt)
            self.draw()
        save_settings(self.settings)
        pygame.quit()

    def handle_events(self) -> bool:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN and event.key == pygame.K_F10:
                self.toggle_settings_overlay()
            if self.settings_state.visible:
                self.handle_settings_event(event)
                continue
            if event.type == pygame.KEYDOWN:
                if event.key == self.keymap.get("menu", pygame.K_ESCAPE):
                    if self.state == "running":
                        self.state = "menu"
                    elif self.state == "menu":
                        self.state = "running"
                        self.reset_game(full_reset=True)
                elif event.key == self.keymap.get("pause", pygame.K_p) and self.state == "running":
                    self.state = "paused"
                elif event.key == pygame.K_r and self.state == "game_over":
                    self.reset_game(full_reset=False)
                    self.state = "running"
                elif event.key == self.keymap.get("activate", pygame.K_LSHIFT):
                    activated = self.player.activate_queued_powerup()
                    if activated:
                        self.audio.play("shield" if activated == "shield" else "powerup")
                elif event.key == pygame.K_RETURN and self.state == "menu":
                    self.reset_game(full_reset=True)
                    self.state = "running"
                elif event.key == pygame.K_RETURN and self.state == "paused":
                    self.state = "running"
                elif event.key == pygame.K_SPACE and self.state == "menu":
                    self.reset_game(full_reset=True)
                    self.state = "running"
                elif event.key in (pygame.K_SPACE, pygame.K_RETURN) and self.state == "game_over":
                    self.reset_game(full_reset=True)
                    self.state = "running"
            elif event.type == pygame.KEYUP and self.state == "paused":
                if event.key == self.keymap.get("pause", pygame.K_p):
                    self.state = "running"
        return True

    def toggle_settings_overlay(self):
        self.settings_state.visible = not self.settings_state.visible
        if self.settings_state.visible:
            self.state_before_settings = self.state
            if self.state == "running":
                self.state = "paused"
        else:
            if self.state_before_settings == "running":
                self.state = "running"
            elif self.state_before_settings:
                self.state = self.state_before_settings
            self.state_before_settings = None

    def handle_settings_event(self, event: pygame.event.Event):
        state = self.settings_state
        state.ensure_entries()
        if event.type == pygame.KEYDOWN:
            if state.rebinding_key:
                self.keymap[state.rebinding_key] = event.key
                self.settings["keymap"] = self.keymap
                state.rebinding_key = None
                save_settings(self.settings)
                return
            if event.key == pygame.K_ESCAPE:
                self.toggle_settings_overlay()
                return
            if event.key in (pygame.K_UP, pygame.K_w):
                state.selected_index = (state.selected_index - 1) % len(state.entries)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                state.selected_index = (state.selected_index + 1) % len(state.entries)
            else:
                entry = state.entries[state.selected_index]
                if entry.kind == "heading":
                    return
                if entry.kind == "control" and event.key == pygame.K_RETURN:
                    state.rebinding_key = entry.key
                    return
                if entry.key in ("music_volume", "sfx_volume") and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d):
                    delta = -0.05 if event.key in (pygame.K_LEFT, pygame.K_a) else 0.05
                    field = "music" if entry.key == "music_volume" else "sfx"
                    self.settings["audio"][field] = min(1.0, max(0.0, self.settings["audio"][field] + delta))
                    self.audio.update_config(self.settings["audio"])
                    save_settings(self.settings)
                elif entry.key in ("music_mute", "sfx_mute") and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN):
                    field = "music" if entry.key == "music_mute" else "sfx"
                    toggle_key = f"{field}_mute"
                    self.settings["audio"][toggle_key] = not self.settings["audio"].get(toggle_key, False)
                    self.audio.update_config(self.settings["audio"])
                    save_settings(self.settings)
                elif entry.key == "ui_scale" and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN):
                    order = ["small", "medium", "large"]
                    current = self.settings["display"].get("ui_scale", "medium")
                    idx = order.index(current)
                    idx = (idx - 1) % len(order) if event.key in (pygame.K_LEFT, pygame.K_a) else (idx + 1) % len(order)
                    self.settings["display"]["ui_scale"] = order[idx]
                    self.hud.set_scale(order[idx])
                    save_settings(self.settings)
                elif entry.key == "high_contrast" and event.key in (pygame.K_RETURN, pygame.K_LEFT, pygame.K_RIGHT, pygame.K_a, pygame.K_d):
                    self.settings["display"]["high_contrast"] = not self.settings["display"].get("high_contrast", False)
                    self.palette = build_palette(
                        self.settings["display"]["high_contrast"],
                        self.settings["display"].get("colorblind", "none"),
                    )
                    self.player.set_palette(self.palette)
                    save_settings(self.settings)
                elif entry.key == "colorblind" and event.key in (pygame.K_LEFT, pygame.K_a, pygame.K_RIGHT, pygame.K_d, pygame.K_RETURN):
                    modes = ["none", "protanopia", "deuteranopia", "tritanopia"]
                    current = self.settings["display"].get("colorblind", "none")
                    idx = modes.index(current)
                    idx = (idx - 1) % len(modes) if event.key in (pygame.K_LEFT, pygame.K_a) else (idx + 1) % len(modes)
                    self.settings["display"]["colorblind"] = modes[idx]
                    self.palette = build_palette(
                        self.settings["display"].get("high_contrast", False),
                        modes[idx],
                    )
                    self.player.set_palette(self.palette)
                    save_settings(self.settings)
                elif entry.key == "reset" and event.key == pygame.K_RETURN:
                    self.settings = json.loads(json.dumps(DEFAULT_SETTINGS))
                    self.keymap = self.settings["keymap"]
                    self.audio.update_config(self.settings["audio"])
                    self.hud.set_scale(self.settings["display"]["ui_scale"])
                    self.palette = build_palette(
                        self.settings["display"]["high_contrast"],
                        self.settings["display"].get("colorblind", "none"),
                    )
                    self.player.set_palette(self.palette)
                    save_settings(self.settings)

    def update(self, dt: float):
        pressed = pygame.key.get_pressed()
        self.player.handle_movement(pressed, self.keymap, dt)
        if pressed[self.keymap.get("fire", pygame.K_SPACE)]:
            shots = self.player.fire(self.total_time)
            if shots:
                self.projectiles.extend(shots)
                self.audio.play("laser")
        self.player.update(dt, self.screen_rect)
        self.update_projectiles(dt)
        self.update_enemies(dt)
        self.effects.update(dt)
        self.starfield.update(dt)
        self.handle_collisions()
        self.update_powerups(dt)
        self.survival_timer += dt
        if self.survival_timer >= 1.0:
            self.score += 5
            self.survival_timer = 0.0
        if self.score >= self.next_extra_life_score:
            self.lives += 1
            self.next_extra_life_score += 1000
        if self.lives <= 0:
            self.state = "game_over"

    def update_projectiles(self, dt: float):
        for projectile in list(self.projectiles):
            projectile.position += projectile.velocity * dt
            projectile.ttl -= dt
            if not self.screen_rect.inflate(100, 100).collidepoint(projectile.position) or projectile.ttl <= 0:
                self.projectiles.remove(projectile)
        for bullet in list(self.enemy_bullets):
            bullet.position += bullet.velocity * dt
            bullet.ttl -= dt
            if not self.screen_rect.inflate(100, 100).collidepoint(bullet.position) or bullet.ttl <= 0:
                self.enemy_bullets.remove(bullet)

    def update_enemies(self, dt: float):
        for asteroid in self.asteroids:
            asteroid.update(dt, self.screen_rect)
        new_bullets: List[EnemyBullet] = []
        for ship in self.enemy_ships:
            new_bullets.extend(ship.update(dt, self.player.position, self.screen_rect))
        if self.boss:
            new_bullets.extend(self.boss.update(dt, self.screen_rect))
        self.enemy_bullets.extend(new_bullets)
        for powerup in list(self.powerups):
            powerup.update(dt)
            if powerup.ttl <= 0:
                self.powerups.remove(powerup)

    def update_powerups(self, dt: float):
        for powerup in self.powerups:
            if powerup.position.x < powerup.radius or powerup.position.x > self.screen_rect.width - powerup.radius:
                powerup.velocity.x *= -1
            if powerup.position.y < powerup.radius:
                powerup.velocity.y = abs(powerup.velocity.y)
            elif powerup.position.y > self.screen_rect.height - powerup.radius:
                powerup.velocity.y *= -0.6

    def spawn_powerup(self, position: pygame.Vector2):
        kind = random.choice(["rapid", "shield", "multi"])
        velocity = pygame.Vector2(random.uniform(-40, 40), random.uniform(40, 100))
        pickup = PowerUpPickup(kind, position.copy(), velocity)
        self.powerups.append(pickup)

    def handle_collisions(self):
        for projectile in list(self.projectiles):
            hit = False
            for asteroid in list(self.asteroids):
                if projectile.position.distance_to(asteroid.position) <= projectile.radius + asteroid.radius:
                    self.score += asteroid.score
                    self.effects.spawn_explosion(asteroid.position, self.palette.get("asteroid", (200, 160, 120)))
                    self.projectiles.remove(projectile)
                    self.asteroids.remove(asteroid)
                    self.asteroids.extend(asteroid.split())
                    if random.random() < 0.12:
                        self.spawn_powerup(asteroid.position)
                    hit = True
                    self.audio.play("explosion")
                    break
            if hit:
                continue
            for ship in list(self.enemy_ships):
                if projectile.position.distance_to(ship.position) <= projectile.radius + ship.radius:
                    ship.health -= projectile.damage
                    self.projectiles.remove(projectile)
                    if ship.health <= 0:
                        self.score += ship.score
                        self.effects.spawn_explosion(ship.position, self.palette.get("enemy", (255, 120, 120)))
                        if random.random() < 0.3:
                            self.spawn_powerup(ship.position)
                        self.enemy_ships.remove(ship)
                        self.audio.play("explosion")
                    break
            if self.boss and projectile in self.projectiles:
                if projectile.position.distance_to(self.boss.position) <= projectile.radius + self.boss.radius:
                    self.boss.health -= projectile.damage
                    self.projectiles.remove(projectile)
                    self.effects.spawn_sparks(self.boss.position, self.palette.get("boss", (255, 200, 150)))
                    if self.boss.health <= 0:
                        self.score += self.boss.score
                        self.effects.spawn_explosion(self.boss.position, self.palette.get("boss", (255, 200, 150)))
                        self.audio.play("explosion")
                        self.boss = None
        # Enemy bullets vs player
        for bullet in list(self.enemy_bullets):
            if bullet.position.distance_to(self.player.position) <= bullet.radius + self.player.radius:
                if not self.player.shield_active:
                    self.take_damage()
                self.enemy_bullets.remove(bullet)
        # Player collisions
        for asteroid in list(self.asteroids):
            if self.player.position.distance_to(asteroid.position) <= self.player.radius + asteroid.radius:
                if not self.player.shield_active:
                    self.take_damage()
                self.asteroids.remove(asteroid)
                self.asteroids.extend(asteroid.split())
                self.effects.spawn_explosion(asteroid.position, self.palette.get("asteroid", (200, 160, 120)))
        for ship in list(self.enemy_ships):
            if self.player.position.distance_to(ship.position) <= self.player.radius + ship.radius:
                if not self.player.shield_active:
                    self.take_damage()
                self.enemy_ships.remove(ship)
                self.effects.spawn_explosion(ship.position, self.palette.get("enemy", (255, 120, 120)))
        if self.boss and self.player.position.distance_to(self.boss.position) <= self.player.radius + self.boss.radius:
            if not self.player.shield_active:
                self.take_damage()
        for powerup in list(self.powerups):
            if self.player.position.distance_to(powerup.position) <= self.player.radius + powerup.radius:
                self.player.queue_powerup(powerup.kind)
                self.powerups.remove(powerup)
                self.audio.play("powerup")
        if not self.asteroids and not self.enemy_ships and not self.boss:
            self.wave += 1
            if self.wave > 10:
                self.state = "game_over"
            else:
                self.spawn_wave(self.wave)

    def take_damage(self):
        self.lives -= 1
        self.effects.trigger_damage_flash()
        self.audio.play("damage")
        self.player.reset((SCREEN_WIDTH / 2, SCREEN_HEIGHT * 0.8))

    def draw(self):
        offset = self.effects.shake.offset()
        world = pygame.Surface(self.screen.get_size(), pygame.SRCALPHA)
        world.fill(self.palette.get("background", (5, 6, 18)))
        self.starfield.draw(world, self.palette.get("stars", (120, 150, 255)))
        if self.state in ("running", "paused"):
            for asteroid in self.asteroids:
                asteroid.draw(world, self.palette)
            for ship in self.enemy_ships:
                ship.draw(world, self.palette)
            if self.boss:
                self.boss.draw(world, self.palette)
            for projectile in self.projectiles:
                pygame.draw.circle(world, projectile.color, projectile.position, int(projectile.radius))
            for bullet in self.enemy_bullets:
                pygame.draw.circle(world, (255, 80, 80), bullet.position, int(bullet.radius))
            for powerup in self.powerups:
                powerup.draw(world, self.palette)
            self.player.draw(world)
            self.effects.draw(world)
        self.screen.fill((0, 0, 0))
        self.screen.blit(world, (int(offset.x), int(offset.y)))
        if self.state in ("running", "paused"):
            self.hud.draw(
                self.screen,
                {
                    "score": int(self.score),
                    "lives": self.lives,
                    "wave": self.wave,
                    "ammo": self.player.ammo,
                    "power_queue": self.player.power_queue,
                },
                self.palette,
            )
        self.effects.apply_overlays(self.screen)
        if self.state == "paused":
            self.overlay.draw_pause(self.screen, self.font_large)
        elif self.state == "menu":
            self.overlay.draw_message(
                self.screen,
                self.font_large,
                "Asteroid Blaster",
                [
                    "Arrow Keys / WASD to move",
                    "Space to fire, Shift to activate power-up",
                    "P to pause, Esc to toggle menu",
                    "Press Enter to start",
                ],
            )
        elif self.state == "game_over":
            message = "Victory!" if self.wave > 10 and self.lives > 0 else "Game Over"
            self.overlay.draw_message(
                self.screen,
                self.font_large,
                message,
                [
                    f"Score: {self.score:,}",
                    "Press R to restart wave",
                    "Press Space to play again",
                ],
            )
        if self.settings_state.visible:
            self.overlay.draw_settings(
                self.screen,
                self.font_medium,
                self.settings_state,
                self.keymap,
                {"music": self.settings["audio"]["music"], "sfx": self.settings["audio"]["sfx"]},
                {"music": self.settings["audio"].get("music_mute", False), "sfx": self.settings["audio"].get("sfx_mute", False)},
                self.settings["display"],
            )
        pygame.display.flip()


def main():
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
