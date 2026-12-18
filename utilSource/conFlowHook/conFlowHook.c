/********************************************************************
 * Module Name
 *		conFlowHook
 *
 * Description:
 *	GNFR-75743 (DC2 "Mickey hang"): the DC2 console ignores XON/XOFF
 *	(Ctrl-Q/Ctrl-S) that arrive on its serial line, and records them.
 *
 *	The console tty runs OPT_TERMINAL, which includes OPT_TANDEM: a
 *	received XOFF stops console output until an XON arrives. Without the
 *	XON the 512-byte write buffer fills, and every task that prints to
 *	the console blocks (the DC setup sequencer, logTask, the shell) while
 *	the CPU, network and Channel Access carry on: the Mickey hang.
 *
 *	Clearing OPT_TANDEM does not hold: the vxWorks 5.2 shell sets its
 *	standard input back to OPT_TERMINAL whenever it starts or restarts
 *	(shellLib, shell()). This module uses the tty protocol hook instead
 *	(ioctl FIOPROTOHOOK). tyIRd() calls the hook with every received byte
 *	before the 7-bit strip and the XON/XOFF check, and drops the byte when
 *	the hook returns TRUE. The shell never touches the hook, so it is set
 *	once at boot and holds.
 *
 *	The hook drops XON and XOFF (0x11/0x13, with or without the parity
 *	bit, since OPT_7_BIT would strip it), counts them, and keeps the last
 *	CFH_RING received bytes with their tick times so that the source of a
 *	stray XOFF can be seen. Every other byte is processed as before:
 *	Ctrl-C, Ctrl-X and typed input are unchanged.
 *
 *	Startup (startup.vws), after the shell objects are loaded:
 *		ld < $(version)/bin/$(arch)/conFlowHook.o
 *		conFlowHookInstall
 *	Inspect from the console or a telnet/rlogin session:
 *		conFlowShow
 *
 *	The hook runs at interrupt level: no blocking calls. logMsg() is
 *	interrupt-safe; it reports at most one line per second.
 *
 ********************************************************************/

#include <vxWorks.h>
#include <ioLib.h>
#include <logLib.h>
#include <tickLib.h>
#include <sysLib.h>
#include <stdio.h>

#define CFH_XON		0x11
#define CFH_XOFF	0x13
#define CFH_RING	32	/* received bytes kept for conFlowShow */

extern int consoleFd;		/* usrConfig.c: the console tty */

/* Global so they can also be read with "d" from a shell. */
int		conFlowInstalled = 0;	/* 1 once the hook is in place */
int		conFlowXoffCount = 0;	/* XOFFs received and dropped */
int		conFlowXonCount  = 0;	/* XONs received and dropped */
ULONG		conFlowLastTick  = 0;	/* tick of the last XON/XOFF */
unsigned int	conFlowRxCount   = 0;	/* every byte received */
unsigned char	conFlowRxByte[CFH_RING] = { 0 };
ULONG		conFlowRxTick[CFH_RING] = { 0 };

LOCAL ULONG	conFlowLogTick = 0;	/* tick of the last logMsg */
LOCAL BOOL	conFlowLogged  = FALSE;

/*******************************************************************
 * conFlowHook - tty protocol hook (interrupt level), called by tyIRd()
 * with every received byte. TRUE: tyIRd drops the byte.
 */
LOCAL BOOL conFlowHook
    (
    int  arg,		/* protoArg, unused */
    char inchar		/* byte as received, parity bit included */
    )
    {
    unsigned char c = (unsigned char) inchar;
    ULONG	  now = tickGet ();
    int		  i   = conFlowRxCount % CFH_RING;

    conFlowRxByte[i] = c;
    conFlowRxTick[i] = now;
    conFlowRxCount++;

    if ((c & 0x7f) != CFH_XOFF && (c & 0x7f) != CFH_XON)
	return (FALSE);

    if ((c & 0x7f) == CFH_XOFF)
	conFlowXoffCount++;
    else
	conFlowXonCount++;
    conFlowLastTick = now;

    if (!conFlowLogged || now - conFlowLogTick >= (ULONG) sysClkRateGet ())
	{
	conFlowLogged  = TRUE;
	conFlowLogTick = now;
	logMsg ("conFlowHook: ignored %s (0x%02x) from the console line; XOFF %d, XON %d so far\n",
		(int) ((c & 0x7f) == CFH_XOFF ? "XOFF" : "XON"), (int) c,
		conFlowXoffCount, conFlowXonCount, 0, 0);
	}
    return (TRUE);
    }

/*******************************************************************
 * conFlowHookInstall - put the hook on the console tty. Call once from
 * the startup script. Returns OK or ERROR.
 */
STATUS conFlowHookInstall (void)
    {
    if (consoleFd < 0)
	{
	printf ("conFlowHookInstall: no console (consoleFd %d)\n", consoleFd);
	return (ERROR);
	}
    if (ioctl (consoleFd, FIOPROTOARG, 0) == ERROR ||
	ioctl (consoleFd, FIOPROTOHOOK, (int) conFlowHook) == ERROR)
	{
	printf ("conFlowHookInstall: ioctl on console fd %d failed\n", consoleFd);
	return (ERROR);
	}
    conFlowInstalled = 1;
    printf ("conFlowHookInstall: console ignores XON/XOFF from its line (GNFR-75743)\n");
    return (OK);
    }

/*******************************************************************
 * conFlowShow - print the counters and the last received bytes,
 * oldest first, with their age in seconds.
 */
STATUS conFlowShow (void)
    {
    ULONG	 now  = tickGet ();
    int		 rate = sysClkRateGet ();
    unsigned int n    = conFlowRxCount;
    unsigned int first;
    unsigned int k;

    printf ("conFlowHook %s; XOFF %d, XON %d, bytes received %u\n",
	    conFlowInstalled ? "installed" : "NOT installed",
	    conFlowXoffCount, conFlowXonCount, n);
    if (conFlowXoffCount + conFlowXonCount > 0)
	printf ("last XON/XOFF %lu s ago\n", (now - conFlowLastTick) / rate);

    first = n > CFH_RING ? n - CFH_RING : 0;
    for (k = first; k < n; k++)
	{
	int i = k % CFH_RING;
	printf ("  rx 0x%02x  %lu s ago\n", conFlowRxByte[i],
		(now - conFlowRxTick[i]) / rate);
	}
    return (OK);
    }
