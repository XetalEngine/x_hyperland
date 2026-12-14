/* Private, same-process GTK drag type used by workspace and running-app icons.
 * The source widget owns an immutable (address, PID, workspace, helper) tuple
 * for the gesture. Launchers and drags from other processes cannot supply it. */
#pragma once
#define FUSION_WINDOW_DRAG "application/x-fusion-workspace-window"
