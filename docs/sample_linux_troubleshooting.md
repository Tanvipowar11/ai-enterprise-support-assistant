# Linux Troubleshooting Guide (Sample)

## Disk full but `df -h` shows free space

If writes fail with "No space left on device" while `df -h` shows free blocks, you have likely run out of inodes.

Check inode usage:

    df -i

If IUse% is 100%, find directories holding huge numbers of small files:

    sudo find / -xdev -type f | cut -d/ -f2-3 | sort | uniq -c | sort -rn | head

Common culprits are session files in /var/lib/php/sessions, mail queues in /var/spool, and old container layers. Delete or rotate them, then re-run `df -i`.

## Disk full because of deleted-but-open files

A process can keep a deleted file open, so the space is not released. List them:

    sudo lsof +L1

Restart the owning service (for example `sudo systemctl restart nginx`) to release the space. Truncating is safer than deleting for live logs: `: > /var/log/app.log`.

## High load average

Load average counts runnable and uninterruptible (D state) processes. Check it with `uptime`, then identify the cause:

    top -o %CPU
    vmstat 1 5
    iostat -x 1 5

High `wa` in vmstat means processes wait on disk I/O, not CPU. Use `iotop -o` to find the offending process.

## systemd service fails to start

1. Check status: `systemctl status myapp.service`
2. Read the logs: `journalctl -u myapp.service -b --no-pager | tail -50`
3. Validate the unit file: `systemd-analyze verify /etc/systemd/system/myapp.service`
4. After editing a unit file, always run `sudo systemctl daemon-reload`.

Exit code 203/EXEC means the ExecStart path is wrong or not executable. Exit code 217/USER means the User= account does not exist.

## SSH connection refused or timing out

"Connection refused" means nothing is listening on the port; "timed out" usually means a firewall is dropping packets.

    sudo systemctl status sshd
    sudo ss -tlnp | grep :22
    sudo ufw status
    sudo firewall-cmd --list-all

For "Permission denied (publickey)", check that ~/.ssh is mode 700 and authorized_keys is mode 600, then read /var/log/auth.log (Debian/Ubuntu) or /var/log/secure (RHEL).

## Out-of-memory (OOM) kills

Confirm an OOM kill with:

    sudo dmesg -T | grep -i "killed process"
    journalctl -k | grep -i oom

Check memory with `free -h` and find top consumers with `ps aux --sort=-%mem | head`. WARNING: `kill -9` gives a process no chance to clean up; try SIGTERM first.
