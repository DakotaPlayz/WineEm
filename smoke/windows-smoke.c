#include <windows.h>
int WINAPI WinMain(HINSTANCE instance, HINSTANCE previous, LPSTR command, int show) {
    (void)instance; (void)previous; (void)command; (void)show;
    MessageBoxA(NULL, "WineEm Windows smoke test: the guest GUI is running.", "WineEm", MB_OK | MB_ICONINFORMATION);
    return 0;
}
