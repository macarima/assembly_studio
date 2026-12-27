/*
 * Contents/MacOS/AssemblyStudio: runs app/main.py with the bundled Python inside this process,
 * so that macOS sees the app itself (name, icon, permissions) and not "python3".
 */
#include <dlfcn.h>
#include <libgen.h>
#include <limits.h>
#include <mach-o/dyld.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(int argc, char *argv[])
{
	char raw[PATH_MAX], exe[PATH_MAX], res[PATH_MAX], path[PATH_MAX + 64], script[PATH_MAX + 64];
	uint32_t n = sizeof(raw);
	int i, m = 0;
	char **args = calloc(argc + 8, sizeof(char *));
	if (_NSGetExecutablePath(raw, &n) != 0 || !realpath(raw, exe)) return 1;
	strcpy(res, exe);
	*strrchr(res, '/') = 0; /* Contents/MacOS */
	*strrchr(res, '/') = 0; /* Contents */
	strcat(res, "/Resources");
	snprintf(path, sizeof(path), "%s/runtime", res);
	setenv("PYTHONHOME", path, 1); /* removed again in main.py */
	setenv("PYTHONNOUSERSITE", "1", 1);
	setenv("PYTHONDONTWRITEBYTECODE", "1", 1); /* the bundle is signed: never write into it */
	unsetenv("PYTHONPATH");
	snprintf(path, sizeof(path), "%s/runtime/lib/libpython3.13.dylib", res);
	void *lib = dlopen(path, RTLD_NOW | RTLD_GLOBAL);
	int (*run)(int, char **) = lib ? (int (*)(int, char **)) dlsym(lib, "Py_BytesMain") : NULL;
	if (!run) { fprintf(stderr, "%s\n", dlerror()); return 1; }
	snprintf(script, sizeof(script), "%s/app/main.py", res);
	args[m++] = exe; args[m++] = "-X"; args[m++] = "utf8"; args[m++] = script;
	for (i = 1; i < argc; ++i) if (strncmp(argv[i], "-psn", 4) != 0) args[m++] = argv[i];
	return run(m, args);
}
