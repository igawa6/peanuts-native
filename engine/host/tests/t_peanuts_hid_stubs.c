// for building t_peanuts_padgate.c (over t_hid.c, with t_hid_stubs.c) on a Linux PC: the front end's join screen as the pad gate test wants it

// The front end's join screen (hle_hid.c has the weak default): counts its openings, front_joined players join (one unless a test sets it)
int front_calls, front_joined = 1;
int front_controller_support(const void *arg, int *count) { (void)arg; front_calls++; if (count) *count = front_joined; return 1; }
