// joins the C entry point (win_main.c) and the C++ main() of flye-modules
int flye_modules_main(int argc, char **argv);
extern "C" int flye_real_main(int argc, char **argv) { return flye_modules_main(argc, argv); }
