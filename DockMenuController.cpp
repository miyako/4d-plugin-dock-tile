//
//  DockMenuController.cpp
//  Dock Tile
//
//  Created by Eric Marchand on 27/07/2021.
//

#include "DockMenuController.h"
#include "C_TEXT.h"
#import <objc/runtime.h>

// A Dock menu action and the 4D process that runs the selected method do not
// share a stack: PA_NewProcess returns before the new process starts. Method
// names therefore wait in this queue (each one retained) until a process takes
// its own entry, so that two clicks cannot run the same method twice.
static NSMutableArray *pendingMethodNames = nil;

static void executeDockMenuMethod()
{
    NSString *methodName = nil;

    @synchronized ([DockMenuController shared]) {
        if ([pendingMethodNames count]) {
            methodName = [[pendingMethodNames objectAtIndex:0] retain];
            [pendingMethodNames removeObjectAtIndex:0];
        }
    }

    if (!methodName) {
        return;
    }

    C_TEXT methodNameText;
    methodNameText.setUTF16String(methodName);

    PA_long32 methodID = PA_GetMethodID((PA_Unichar *)methodNameText.getUTF16StringPtr());
    if (methodID) {
        PA_ExecuteMethodByID(methodID, NULL, 0);
    }

    [methodName release];
}

@implementation DockMenuController

@synthesize menu;

+ (id)shared
{
    static DockMenuController *sharedInstance = nil;
    static dispatch_once_t onceToken;
    dispatch_once(&onceToken, ^{
        sharedInstance = [[self alloc] init];
        sharedInstance.menu = [[NSMenu alloc] initWithTitle:@"dock app menu"];
        [sharedInstance.menu setAutoenablesItems: NO];
        dispatch_async(dispatch_get_main_queue(), ^{
            id delegate = [[NSApplication sharedApplication] delegate];
            if (!delegate) {
                return;
            }
            Method delegateMethod = class_getInstanceMethod([sharedInstance class], @selector(applicationDockMenu:));
            if (delegateMethod) {
                IMP imp = method_getImplementation(delegateMethod);
                class_addMethod([delegate class], @selector(applicationDockMenu:), imp, method_getTypeEncoding(delegateMethod));
            }
        });
    });
    return sharedInstance;
}

- (void) clearAll
{
    // DOCK SET MENU runs on the calling 4D process's thread; the menu itself
    // may only be mutated on the main thread.
    dispatch_async(dispatch_get_main_queue(), ^{
        [menu removeAllItems];
    });
}

- (void) add:(DockMenuItem)item
{
    if (!item.title || !item.methodName) {
        return;
    }

    // The caller's strings are autoreleased on the 4D thread. Copy them now,
    // while they are alive, and release the copies inside the main-thread block.
    NSString *title = [item.title copy];
    NSString *methodName = [item.methodName copy];

    dispatch_async(dispatch_get_main_queue(), ^{
        NSMenuItem *menuItem = [[NSMenuItem alloc] initWithTitle: title
                                                          action: @selector(menuItemAction:)
                                                   keyEquivalent: @""];
        [menuItem setEnabled: YES];
        [menuItem setTarget: self];
        [menuItem setRepresentedObject: methodName];
        [menu addItem: menuItem];
        [menuItem release];
        [title release];
        [methodName release];
    });
}

- (void) menuItemAction:(NSMenuItem *)sender
{
    NSString *methodName = [sender representedObject];
    if (!methodName) {
        return;
    }

    // schedule it in a process that can execute 4D code
    @synchronized ([DockMenuController shared]) {
        if (!pendingMethodNames) {
            pendingMethodNames = [[NSMutableArray alloc] init];
        }
        [pendingMethodNames addObject: methodName];
    }

    // "$dockmenu": the leading $ asks 4D not to show the process in its lists.
    PA_NewProcess((void *)executeDockMenuMethod, 0, (PA_Unichar *)"$\0d\0o\0c\0k\0m\0e\0n\0u\0");
}

- (NSMenu *)applicationDockMenu:(NSApplication *)sender
{
    if ([[[DockMenuController shared] menu] numberOfItems] > 0) {
        return [[DockMenuController shared] menu];
    }
    return nil;
}

@end
