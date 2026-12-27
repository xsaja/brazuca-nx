// wc14-nx (2026-12-27): the console's own controllers screen, asked for by the port (wc14_controllers.cpp).
#pragma once
// Asks for it `delay_ms` from now (the caller goes on): the game's input thread opens it then. `why`: for the log.
void Wc14OpenControllers(int delay_ms, const char* why);
// From the game's limiter for its input thread (sub_82359A38, some 190 times a second on every screen).
void Wc14ControllersTick();
// The game has just loaded the pads of its side selection: the console's screen opens once a session, never in handheld mode.
void Wc14SidesLoaded();
