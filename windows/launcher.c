/* AssemblyStudio.exe: starts runtime\pythonw.exe app\main.py from its own folder. */
#include <windows.h>
#include <shellapi.h>
#include <stdlib.h>
#include <wchar.h>

static int fail(const wchar_t *msg)
{
	MessageBoxW(NULL, msg, L"Assembly Studio", MB_ICONERROR);
	return 1;
}

int WINAPI wWinMain(HINSTANCE h, HINSTANCE p, LPWSTR args, int show)
{
	static wchar_t dir[32768], exe[32768], script[32768], cmd[32768 * 2];
	(void) h; (void) p; (void) show;
	DWORD n = GetModuleFileNameW(NULL, dir, 32000);
	while (n && dir[n - 1] != L'\\') --n;
	dir[n] = 0;
	wcscpy(exe, dir); wcscat(exe, L"runtime\\pythonw.exe");
	wcscpy(script, dir); wcscat(script, L"app\\main.py");
	if (GetFileAttributesW(exe) == INVALID_FILE_ATTRIBUTES || GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES)
		return fail(L"프로그램 파일을 찾을 수 없습니다.\nZIP 압축을 모두 푼 다음, 푼 폴더에서 실행해 주세요.");
	/* do not pick up settings of another Python on this PC */
	SetEnvironmentVariableW(L"PYTHONHOME", NULL);
	SetEnvironmentVariableW(L"PYTHONPATH", NULL);
	SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
	SetEnvironmentVariableW(L"PYTHONNOUSERSITE", L"1");
	SetEnvironmentVariableW(L"PYTHONDONTWRITEBYTECODE", L"1");
	_snwprintf(cmd, 65535, L"\"%ls\" \"%ls\" %ls", exe, script, args ? args : L"");
	STARTUPINFOW si;
	PROCESS_INFORMATION pi;
	ZeroMemory(&si, sizeof(si));
	si.cb = sizeof(si);
	if (!CreateProcessW(exe, cmd, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi))
		return fail(L"프로그램을 시작하지 못했습니다. 백신 프로그램이 막고 있는지 확인해 주세요.");
	/* pythonw has no console: report an early crash instead of vanishing silently */
	if (WaitForSingleObject(pi.hProcess, 8000) == WAIT_OBJECT_0) {
		DWORD code = 0;
		GetExitCodeProcess(pi.hProcess, &code);
		if (code) return fail(L"프로그램이 시작 중에 종료되었습니다.\n같은 폴더의 diagnose.cmd 를 실행하면 자세한 원인을 볼 수 있습니다.");
	}
	return 0;
}
