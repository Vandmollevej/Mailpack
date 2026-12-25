/* Mailpack kører som en almindelig bruger uden root. Postfix prøver at skifte bruger og
 * gruppe i sine underprocesser, hvilket ikke er tilladt uden root og heller ikke nødvendigt,
 * fordi alle processer allerede kører som den rigtige bruger. Disse kald gøres derfor til
 * tomme handlinger. Indlæses kun for Postfix (LD_PRELOAD). */
#define _GNU_SOURCE
#include <grp.h>
#include <sys/types.h>
#include <unistd.h>

int initgroups(const char *user, gid_t group) { (void)user; (void)group; return 0; }
int setgroups(size_t n, const gid_t *list) { (void)n; (void)list; return 0; }
int setuid(uid_t u) { (void)u; return 0; }
int seteuid(uid_t u) { (void)u; return 0; }
int setgid(gid_t g) { (void)g; return 0; }
int setegid(gid_t g) { (void)g; return 0; }
int setreuid(uid_t r, uid_t e) { (void)r; (void)e; return 0; }
int setregid(gid_t r, gid_t e) { (void)r; (void)e; return 0; }
int setresuid(uid_t r, uid_t e, uid_t s) { (void)r; (void)e; (void)s; return 0; }
int setresgid(gid_t r, gid_t e, gid_t s) { (void)r; (void)e; (void)s; return 0; }
int chroot(const char *p) { (void)p; return 0; }
