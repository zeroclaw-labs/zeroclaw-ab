// Read only the benchmark child's process metrics. Use the local SDK's ABI.
#include <libproc.h>
#include <mach/mach_time.h>
#include <stdint.h>
#include <sys/resource.h>
#include <unistd.h>

int zc_sample(int pid, uint64_t *out) {
    struct rusage_info_v4 ru = {0};
    struct proc_taskinfo task = {0};
    struct proc_fdinfo fds[4096];
    if (proc_pid_rusage(pid, RUSAGE_INFO_V4, (rusage_info_t *)&ru)) return -1;
    if (proc_pidinfo(pid, PROC_PIDTASKINFO, 0, &task, sizeof(task)) != sizeof(task)) return -2;
    int bytes = proc_pidinfo(pid, PROC_PIDLISTFDS, 0, fds, sizeof(fds));
    if (bytes <= 0 || bytes >= (int)sizeof(fds)) return -3;
    out[0] = ru.ri_phys_footprint;
    out[1] = ru.ri_resident_size;
    out[2] = ru.ri_lifetime_max_phys_footprint;
    out[3] = ru.ri_user_time + ru.ri_system_time;
    out[4] = task.pti_threadnum;
    out[5] = bytes / sizeof(struct proc_fdinfo);
    out[6] = ru.ri_logical_writes;
    out[7] = ru.ri_interrupt_wkups;
    out[8] = task.pti_csw;
    return 0;
}

double zc_timebase(void) {
    mach_timebase_info_data_t info;
    if (mach_timebase_info(&info)) return 0;
    return (double)info.numer / (double)info.denom;
}
