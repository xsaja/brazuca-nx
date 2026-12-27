// wc14-nx (2026-12-27): the console's own controllers screen, asked for by the port (wc14_controllers.cpp).
#pragma once
// Opens it `delay_ms` from now, from a thread of its own (the caller goes on). `why`: for the log.
void Wc14OpenControllers(int delay_ms, const char* why);
// The game has just loaded the pads of its side selection: the console's screen opens once a session, never in handheld mode.
void Wc14SidesLoaded();
