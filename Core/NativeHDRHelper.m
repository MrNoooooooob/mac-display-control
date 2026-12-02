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

// MonitorPanel's manager supplies the fully enumerated display objects.
// A direct initializer is retained as a fallback for OS versions without it.
static id lookupDisplay(CGDirectDisplayID displayID) {
    SEL idSelector = NSSelectorFromString(@"displayID");
    Class managerClass = NSClassFromString(@"MPDisplayMgr");
    SEL shared = NSSelectorFromString(@"sharedMgr");
    SEL displaysSelector = NSSelectorFromString(@"displays");
    id manager = nil;
    if (managerClass && [managerClass respondsToSelector:shared])
        manager = ((id (*)(id, SEL))objc_msgSend)((id)managerClass, shared);
    if (!manager && managerClass)
        manager = [[managerClass alloc] init];
    if (manager && [manager respondsToSelector:displaysSelector]) {
        NSArray *displays = ((id (*)(id, SEL))objc_msgSend)(manager, displaysSelector);
        for (id display in displays) {
            if ([display respondsToSelector:idSelector] &&
                ((int (*)(id, SEL))objc_msgSend)(display, idSelector) == (int)displayID)
                return display;
        }
    }
    Class displayClass = NSClassFromString(@"MPDisplay");
    SEL initializer = NSSelectorFromString(@"initWithCGSDisplayID:");
    if (!displayClass || ![displayClass instancesRespondToSelector:initializer]) return nil;
    id allocated = ((id (*)(id, SEL))objc_msgSend)((id)displayClass, @selector(alloc));
    id display = ((id (*)(id, SEL, int))objc_msgSend)(allocated, initializer, (int)displayID);
    if (![display respondsToSelector:idSelector] ||
        ((int (*)(id, SEL))objc_msgSend)(display, idSelector) != (int)displayID) return nil;
    return display;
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
        if (![operation isEqualToString:@"status"] &&
            CGDisplayMirrorsDisplay(displayID) != kCGNullDirectDisplay)
            return fail("Mirrored display: HDR control refused", 4);

        void *framework = dlopen("/System/Library/PrivateFrameworks/MonitorPanel.framework/MonitorPanel",
                                 RTLD_LAZY | RTLD_LOCAL);
        if (!framework) return fail("MonitorPanel unavailable on this macOS version", 5);

        Class cls = NSClassFromString(@"MPDisplay");
        SEL hasHDR = NSSelectorFromString(@"hasHDRModes");
        SEL current = NSSelectorFromString(@"preferHDRModes");
        SEL setHDR = NSSelectorFromString(@"setPreferHDRModes:");
        if (!cls ||
            ![cls instancesRespondToSelector:hasHDR] ||
            ![cls instancesRespondToSelector:current] ||
            ![cls instancesRespondToSelector:setHDR])
            return fail("MonitorPanel selectors are unsupported", 5);

        @try {
            id display = lookupDisplay(displayID);
            if (!display) return fail("MonitorPanel could not resolve the selected physical monitor", 5);
            BOOL supported = ((BOOL (*)(id, SEL))objc_msgSend)(display, hasHDR);
            if (!supported) { puts("unsupported"); return 0; }
            BOOL wasEnabled = ((BOOL (*)(id, SEL))objc_msgSend)(display, current);
            if ([operation isEqualToString:@"status"]) {
                puts(wasEnabled ? "on" : "off"); return 0;
            }

            BOOL target = [operation isEqualToString:@"on"];
            if (wasEnabled != target) {
                ((void (*)(id, SEL, BOOL))objc_msgSend)(display, setHDR, target);
            }
            // Let the display server and MonitorPanel process asynchronous
            // reconfiguration. Never force a different resolution or Hz.
            BOOL confirmed = NO;
            BOOL verified = NO;
            for (int attempt = 0; attempt < 12; ++attempt) {
                [[NSRunLoop currentRunLoop] runUntilDate:
                    [NSDate dateWithTimeIntervalSinceNow:0.25]];
                if (!displayIsOnline(displayID) ||
                    CGDisplayMirrorsDisplay(displayID) != kCGNullDirectDisplay)
                    return fail("Display changed or became mirrored during HDR switch", 6);
                id refreshed = lookupDisplay(displayID);
                if (!refreshed) continue;
                confirmed = ((BOOL (*)(id, SEL))objc_msgSend)(refreshed, current);
                if (confirmed == target) { verified = YES; break; }
            }
            if (!verified) return fail("macOS did not confirm HDR switch within 3 seconds", 6);
            puts(confirmed ? "on" : "off");
            return 0;
        } @catch (NSException *exception) {
            fprintf(stderr, "MonitorPanel exception: %s\n", exception.reason.UTF8String);
            puts("error");
            return 7;
        }
    }
}
