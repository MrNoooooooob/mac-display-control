// Copyright © 2026 MrNoooooooob. MIT.
// Experimental macOS-only native HDR switch. Private MonitorPanel selectors
// are resolved at runtime. No root, SIP changes, mode switches, or UI scripting.
#import <Foundation/Foundation.h>
#import <CoreGraphics/CoreGraphics.h>
#import <objc/message.h>
#import <objc/runtime.h>
#import <dlfcn.h>
#import <unistd.h>
#import <errno.h>
#import <stdlib.h>

static int fail(const char *reason, int code) {
    fprintf(stderr, "%s\n", reason);
    printf("error\n");
    return code;
}

static BOOL displayIsOnline(CGDirectDisplayID id) {
    CGDirectDisplayID ids[64];
    uint32_t count = 0;
    if (CGGetOnlineDisplayList(64, ids, &count) != kCGErrorSuccess) return NO;
    for (uint32_t i = 0; i < count; ++i) if (ids[i] == id) return YES;
    return NO;
}

int main(int argc, const char *argv[]) {
    @autoreleasepool {
        if (argc != 3) return fail("Usage: mdc-hdr-helper status|on|off <CGDisplayID>", 2);
        NSString *operation = [NSString stringWithUTF8String:argv[1]];
        if (![@[@"status", @"on", @"off"] containsObject:operation])
            return fail("Unsupported command", 2);

        errno = 0;
        char *end = NULL;
        unsigned long parsed = strtoul(argv[2], &end, 10);
        if (errno || end == argv[2] || *end != '\0' || parsed == 0 || parsed > UINT32_MAX)
            return fail("Invalid display ID", 2);
        CGDirectDisplayID displayID = (CGDirectDisplayID)parsed;
        if (!displayIsOnline(displayID) || CGDisplayIsBuiltin(displayID))
            return fail("Display unavailable or built-in", 3);
        // Never switch an externally mirrored display. The app also checks
        // sessions it owns (whose master may not be reported as a slave).
        if (CGDisplayMirrorsDisplay(displayID) != kCGNullDirectDisplay)
            return fail("Mirrored display: HDR control refused", 4);

        void *framework = dlopen("/System/Library/PrivateFrameworks/MonitorPanel.framework/MonitorPanel",
                                 RTLD_LAZY | RTLD_LOCAL);
        if (!framework) return fail("MonitorPanel unavailable on this macOS version", 5);

        Class cls = NSClassFromString(@"MPDisplay");
        SEL init = NSSelectorFromString(@"initWithCGSDisplayID:");
        SEL hasHDR = NSSelectorFromString(@"hasHDRModes");
        SEL current = NSSelectorFromString(@"preferHDRModes");
        SEL setHDR = NSSelectorFromString(@"setPreferHDRModes:");
        if (!cls || ![cls instancesRespondToSelector:init] ||
            ![cls instancesRespondToSelector:hasHDR] ||
            ![cls instancesRespondToSelector:current] ||
            ![cls instancesRespondToSelector:setHDR])
            return fail("MonitorPanel selectors are unsupported", 5);

        @try {
            id allocated = ((id (*)(id, SEL))objc_msgSend)((id)cls, @selector(alloc));
            id display = ((id (*)(id, SEL, int))objc_msgSend)(allocated, init, (int)displayID);
            if (!display) return fail("Failed to open physical display", 5);
            SEL actualDisplayID = NSSelectorFromString(@"displayID");
            if (![display respondsToSelector:actualDisplayID] ||
                ((int (*)(id, SEL))objc_msgSend)(display, actualDisplayID) != (int)displayID)
                return fail("MonitorPanel display identity does not match", 5);
            BOOL supported = ((BOOL (*)(id, SEL))objc_msgSend)(display, hasHDR);
            if (!supported) { puts("unsupported"); return 0; }
            BOOL wasEnabled = ((BOOL (*)(id, SEL))objc_msgSend)(display, current);
            if ([operation isEqualToString:@"status"]) {
                puts(wasEnabled ? "on" : "off"); return 0;
            }

            BOOL target = [operation isEqualToString:@"on"];
            if (wasEnabled != target) {
                ((void (*)(id, SEL, BOOL))objc_msgSend)(display, setHDR, target);
                usleep(300000);
            }
            // Recreate the object so we do not rely on an obsolete cached value.
            id refreshedAlloc = ((id (*)(id, SEL))objc_msgSend)((id)cls, @selector(alloc));
            id refreshed = ((id (*)(id, SEL, int))objc_msgSend)(refreshedAlloc, init, (int)displayID);
            if (!refreshed) return fail("Unable to confirm HDR state", 6);
            BOOL confirmed = ((BOOL (*)(id, SEL))objc_msgSend)(refreshed, current);
            if (confirmed != target) return fail("macOS did not accept HDR state", 6);
            puts(confirmed ? "on" : "off");
            return 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "MonitorPanel exception: %s\n", exception.reason.UTF8String);
            puts("error");
            return 7;
        }
    }
}
