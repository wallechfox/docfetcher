#!/usr/bin/env python3
"""Patch Eclipse SWT 4.17 sources so the GTK3 natives work on GTK 3.18 (Ubuntu 16.04).

Two problems make stock SWT 4.17 (and newer, e.g. 3.126.0) crash on GTK 3.18.9:
  1. FileDialog / DirectoryDialog unconditionally call the GtkNativeDialog API
     (GTK 3.20+).  SWT 4.15 still had a GTK version check and the classic
     gtk_file_chooser_dialog_new + gtk_dialog_run fallback; port that back.
  2. os.c directly references gtk_native_dialog_run (GTK 3.20) and
     gtk_popover_popdown (GTK 3.22), producing lazy-bound undefined symbols
     that abort the JVM (symbol lookup error) as soon as the code path is hit.
     Load them through GTK_LOAD_FUNCTION (dlsym) like the other optional GTK
     functions; the Java fallback above keeps GTK < 3.20 away from them.

Usage: patch-swt-4.17-gtk318.py <swt-src-dir>
"""
import re
import sys
from pathlib import Path

SRC = Path(sys.argv[1])

FILEDIALOG_OPEN_CHOOSER = '''String openChooserDialog () {
\tbyte [] titleBytes = Converter.wcsToMbcs (title, true);
\tint action = (style & SWT.SAVE) != 0 ?
\t\tGTK.GTK_FILE_CHOOSER_ACTION_SAVE :
\t\tGTK.GTK_FILE_CHOOSER_ACTION_OPEN;
\tlong shellHandle = parent.topHandle ();
\tDisplay display = parent != null ? parent.getDisplay (): Display.getCurrent ();
\tif (display.getDismissalAlignment() == SWT.RIGHT) {
\t\thandle = GTK.gtk_file_chooser_dialog_new (titleBytes, shellHandle, action, GTK.GTK_NAMED_LABEL_CANCEL, GTK.GTK_RESPONSE_CANCEL, GTK.GTK_NAMED_LABEL_OK, GTK.GTK_RESPONSE_OK, 0);
\t} else {
\t\thandle = GTK.gtk_file_chooser_dialog_new (titleBytes, shellHandle, action, GTK.GTK_NAMED_LABEL_OK, GTK.GTK_RESPONSE_OK, GTK.GTK_NAMED_LABEL_CANCEL, GTK.GTK_RESPONSE_CANCEL, 0);
\t}
\tif (handle == 0) error (SWT.ERROR_NO_HANDLES);
\tGTK.gtk_window_set_modal (handle, true);
\tlong group = GTK.gtk_window_get_group(0);
\tGTK.gtk_window_group_add_window (group, handle);
\tlong pixbufs = GTK.gtk_window_get_icon_list (shellHandle);
\tif (pixbufs != 0) {
\t\tGTK.gtk_window_set_icon_list (handle, pixbufs);
\t\tOS.g_list_free (pixbufs);
\t}
\tif (uriMode) {
\t\tGTK.gtk_file_chooser_set_local_only (handle, false);
\t}
\tpresetChooserDialog ();
\tdisplay.addIdleProc ();
\tString answer = null;
\tDialog oldModal = null;
\tif (GTK.gtk_window_get_modal (handle)) {
\t\toldModal = display.getModalDialog ();
\t\tdisplay.setModalDialog (this);
\t}
\tint signalId = 0;
\tlong hookId = 0;
\tif ((style & SWT.RIGHT_TO_LEFT) != 0) {
\t\tsignalId = OS.g_signal_lookup (OS.map, GTK.GTK_TYPE_WIDGET());
\t\thookId = OS.g_signal_add_emission_hook (signalId, 0, display.emissionProc, handle, 0);
\t}
\tdisplay.externalEventLoop = true;
\tdisplay.sendPreExternalEventDispatchEvent ();
\tint response = GTK.gtk_dialog_run (handle);
\t/*
\t* This call to gdk_threads_leave() is a temporary work around
\t* to avoid deadlocks when gdk_threads_init() is called by native
\t* code outside of SWT (i.e AWT, etc). It ensures that the current
\t* thread leaves the GTK lock acquired by the function above.
\t*/
\tif (!GTK.GTK4) GDK.gdk_threads_leave();
\tdisplay.externalEventLoop = false;
\tdisplay.sendPostExternalEventDispatchEvent ();
\tif ((style & SWT.RIGHT_TO_LEFT) != 0) {
\t\tOS.g_signal_remove_emission_hook (signalId, hookId);
\t}
\tif (GTK.gtk_window_get_modal (handle)) {
\t\tdisplay.setModalDialog (oldModal);
\t}
\tif (response == GTK.GTK_RESPONSE_OK) {
\t\tanswer = computeResultChooserDialog ();
\t}
\tdisplay.removeIdleProc ();
\tGTK.gtk_widget_destroy (handle);
\treturn answer;
}'''

DIRECTORYDIALOG_OPEN_CHOOSER = '''String openChooserDialog () {
\tbyte [] titleBytes = Converter.wcsToMbcs (title, true);
\tlong shellHandle = parent.topHandle ();
\tDisplay display = parent != null ? parent.getDisplay (): Display.getCurrent ();
\tlong handle = 0;
\tif (display.getDismissalAlignment() == SWT.RIGHT) {
\t\thandle = GTK.gtk_file_chooser_dialog_new (titleBytes, shellHandle, GTK.GTK_FILE_CHOOSER_ACTION_SELECT_FOLDER, GTK.GTK_NAMED_LABEL_CANCEL, GTK.GTK_RESPONSE_CANCEL, GTK.GTK_NAMED_LABEL_OK, GTK.GTK_RESPONSE_OK, 0);
\t} else {
\t\thandle = GTK.gtk_file_chooser_dialog_new (titleBytes, shellHandle, GTK.GTK_FILE_CHOOSER_ACTION_SELECT_FOLDER, GTK.GTK_NAMED_LABEL_OK, GTK.GTK_RESPONSE_OK, GTK.GTK_NAMED_LABEL_CANCEL, GTK.GTK_RESPONSE_CANCEL, 0);
\t}
\tif (handle == 0) error (SWT.ERROR_NO_HANDLES);
\tlong group = GTK.gtk_window_get_group(0);
\tGTK.gtk_window_group_add_window (group, handle);
\tGTK.gtk_window_set_modal (handle, true);
\tlong pixbufs = GTK.gtk_window_get_icon_list (shellHandle);
\tif (pixbufs != 0) {
\t\tGTK.gtk_window_set_icon_list (handle, pixbufs);
\t\tOS.g_list_free (pixbufs);
\t}
\tif (filterPath != null && filterPath.length () > 0) {
\t\tStringBuilder stringBuilder = new StringBuilder ();
\t\t/* filename must be a full path */
\t\tif (!filterPath.startsWith (SEPARATOR)) {
\t\t\tstringBuilder.append (SEPARATOR);
\t\t}
\t\tstringBuilder.append (filterPath);
\t\tbyte [] buffer = Converter.wcsToMbcs (stringBuilder.toString (), true);
\t\t/*
\t\t * in GTK version 2.10, gtk_file_chooser_set_current_folder requires path
\t\t * to be true canonical path. So using realpath to convert the path to
\t\t * true canonical path.
\t\t */
\t\tlong ptr = OS.realpath (buffer, null);
\t\tif (ptr != 0) {
\t\t\tGTK.gtk_file_chooser_set_current_folder (handle, ptr);
\t\t\tOS.g_free (ptr);
\t\t}
\t}
\tif (message.length () > 0) {
\t\tbyte [] buffer = Converter.wcsToMbcs (message, true);
\t\tlong box = GTK.gtk_box_new (GTK.GTK_ORIENTATION_HORIZONTAL, 0);
\t\tGTK.gtk_box_set_homogeneous (box, false);
\t\tif (box == 0) error (SWT.ERROR_NO_HANDLES);
\t\tlong label = GTK.gtk_label_new (buffer);
\t\tif (label == 0) error (SWT.ERROR_NO_HANDLES);
\t\tGTK.gtk_container_add (box, label);
\t\tGTK.gtk_widget_show (label);
\t\tGTK.gtk_label_set_line_wrap (label, true);
\t\tGTK.gtk_label_set_justify (label, GTK.GTK_JUSTIFY_CENTER);
\t\tGTK.gtk_file_chooser_set_extra_widget (handle, box);
\t}
\tString answer = null;
\tdisplay.addIdleProc ();
\tDialog oldModal = null;
\tif (GTK.gtk_window_get_modal (handle)) {
\t\toldModal = display.getModalDialog ();
\t\tdisplay.setModalDialog (this);
\t}
\tint signalId = 0;
\tlong hookId = 0;
\tif ((style & SWT.RIGHT_TO_LEFT) != 0) {
\t\tsignalId = OS.g_signal_lookup (OS.map, GTK.GTK_TYPE_WIDGET());
\t\thookId = OS.g_signal_add_emission_hook (signalId, 0, display.emissionProc, handle, 0);
\t}
\tdisplay.externalEventLoop = true;
\tdisplay.sendPreExternalEventDispatchEvent ();
\tint response = GTK.gtk_dialog_run (handle);
\t/*
\t* This call to gdk_threads_leave() is a temporary work around
\t* to avoid deadlocks when gdk_threads_init() is called by native
\t* code outside of SWT (i.e AWT, etc). It ensures that the current
\t* thread leaves the GTK lock acquired by the function above.
\t*/
\tif (!GTK.GTK4) GDK.gdk_threads_leave();
\tdisplay.externalEventLoop = false;
\tdisplay.sendPostExternalEventDispatchEvent ();
\tif ((style & SWT.RIGHT_TO_LEFT) != 0) {
\t\tOS.g_signal_remove_emission_hook (signalId, hookId);
\t}
\tif (GTK.gtk_window_get_modal (handle)) {
\t\tdisplay.setModalDialog (oldModal);
\t}
\tif (response == GTK.GTK_RESPONSE_OK) {
\t\tlong path = GTK.gtk_file_chooser_get_filename (handle);
\t\tif (path != 0) {
\t\t\tlong utf8Ptr = OS.g_filename_to_utf8 (path, -1, null, null, null);
\t\t\tif (utf8Ptr == 0) utf8Ptr = OS.g_filename_display_name (path);
\t\t\tif (path != utf8Ptr) OS.g_free (path);
\t\t\tif (utf8Ptr != 0) {
\t\t\t\tlong [] items_written = new long [1];
\t\t\t\tlong utf16Ptr = OS.g_utf8_to_utf16 (utf8Ptr, -1, null, items_written, null);
\t\t\t\tOS.g_free (utf8Ptr);
\t\t\t\tif (utf16Ptr != 0) {
\t\t\t\t\tint clength = (int)items_written [0];
\t\t\t\t\tchar [] chars = new char [clength];
\t\t\t\t\tC.memmove (chars, utf16Ptr, clength * 2);
\t\t\t\t\tOS.g_free (utf16Ptr);
\t\t\t\t\tanswer = new String (chars);
\t\t\t\t\tfilterPath = answer;
\t\t\t\t}
\t\t\t}
\t\t}
\t}
\tdisplay.removeIdleProc ();
\tGTK.gtk_widget_destroy (handle);
\treturn answer;
}'''


def insert_method_after(s, signature, method_text):
    """Insert method_text right after the method starting with signature."""
    i = s.find(signature)
    if i < 0 or s.find(signature, i + 1) >= 0:
        raise SystemExit('anchor method not found exactly once: %r' % signature)
    j = s.index('{', i)
    depth = 0
    k = j
    while True:
        ch = s[k]
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                break
        k += 1
    return s[:k + 1] + '\n' + method_text + s[k + 1:]


def patch_java(rel, classic_method):
    p = SRC / rel
    s = p.read_text(encoding='utf-8')
    pat = re.compile(r'public String open \(\) \{\s*return openNativeChooserDialog\(\);\s*\}')
    replacement = (
        'public String open () {\n'
        '\tif (GTK.GTK_VERSION >= OS.VERSION(3, 20, 0)) {\n'
        '\t\treturn openNativeChooserDialog();\n'
        '\t} else {\n'
        '\t\treturn openChooserDialog();\n'
        '\t}\n'
        '}'
    )
    new_s, n = pat.subn(replacement, s, count=1)
    if n != 1:
        raise SystemExit('%s: open() pattern not found' % rel)
    if 'String openChooserDialog ()' in new_s:
        raise SystemExit('%s: openChooserDialog already exists' % rel)
    new_s = insert_method_after(new_s, 'String openNativeChooserDialog () {', classic_method)
    p.write_text(new_s, encoding='utf-8', newline='\n')
    print('patched', rel)


def patch_gtk_java():
    """Re-add the gtk_file_chooser_dialog_new binding dropped in SWT 4.16+."""
    p = SRC / 'org/eclipse/swt/internal/gtk/GTK.java'
    s = p.read_text(encoding='utf-8')
    anchor = '\tpublic static final native long gtk_file_chooser_get_filename(long chooser);'
    if s.count(anchor) != 1:
        raise SystemExit('GTK.java: gtk_file_chooser_get_filename anchor not found exactly once')
    decl = ('\tpublic static final native long gtk_file_chooser_dialog_new(byte[] title, long parent, '
            'int action, byte[] first_button_text, int first_button_id, byte[] second_button_text, '
            'int second_button_id, long terminator);\n')
    if 'gtk_file_chooser_dialog_new(' in s:
        raise SystemExit('GTK.java: gtk_file_chooser_dialog_new already present')
    s = s.replace(anchor, decl + anchor)
    p.write_text(s, encoding='utf-8', newline='\n')
    print('patched GTK.java (gtk_file_chooser_dialog_new)')


def patch_os_c():
    p = SRC / 'os.c'
    s = p.read_text(encoding='utf-8')

    # Re-add the JNI wrapper for gtk_file_chooser_dialog_new (removed after SWT 4.15;
    # the symbol exists in GTK 3.18 and is used by the classic dialog fallback).
    anchor = '#ifndef NO_gtk_1file_1chooser_1get_1filename\n'
    binding = '''#ifndef NO_gtk_1file_1chooser_1dialog_1new
JNIEXPORT jlong JNICALL GTK_NATIVE(gtk_1file_1chooser_1dialog_1new)
\t(JNIEnv *env, jclass that, jbyteArray arg0, jlong arg1, jint arg2, jbyteArray arg3, jint arg4, jbyteArray arg5, jint arg6, jlong arg7)
{
\tjbyte *lparg0=NULL;
\tjbyte *lparg3=NULL;
\tjbyte *lparg5=NULL;
\tjlong rc = 0;
\tGTK_NATIVE_ENTER(env, that, gtk_1file_1chooser_1dialog_1new_FUNC);
\tif (arg0) if ((lparg0 = (*env)->GetByteArrayElements(env, arg0, NULL)) == NULL) goto fail;
\tif (arg3) if ((lparg3 = (*env)->GetByteArrayElements(env, arg3, NULL)) == NULL) goto fail;
\tif (arg5) if ((lparg5 = (*env)->GetByteArrayElements(env, arg5, NULL)) == NULL) goto fail;
\trc = (jlong)gtk_file_chooser_dialog_new((const gchar *)lparg0, (GtkWindow *)arg1, arg2, (const gchar *)lparg3, arg4, (const gchar *)lparg5, arg6, (const gchar *)NULL);
fail:
\tif (arg5 && lparg5) (*env)->ReleaseByteArrayElements(env, arg5, lparg5, 0);
\tif (arg3 && lparg3) (*env)->ReleaseByteArrayElements(env, arg3, lparg3, JNI_ABORT);
\tif (arg0 && lparg0) (*env)->ReleaseByteArrayElements(env, arg0, lparg0, JNI_ABORT);
\tGTK_NATIVE_EXIT(env, that, gtk_1file_1chooser_1dialog_1new_FUNC);
\treturn rc;
}
#endif

'''
    if s.count(anchor) != 1:
        raise SystemExit('os.c: gtk_file_chooser_get_filename anchor not found exactly once')
    if 'gtk_1file_1chooser_1dialog_1new' in s:
        raise SystemExit('os.c: gtk_file_chooser_dialog_new binding already present')
    s = s.replace(anchor, binding + anchor)

    old = '\trc = (jint)gtk_native_dialog_run((GtkNativeDialog *)arg0);'
    new = '''/*
\trc = (jint)gtk_native_dialog_run((GtkNativeDialog *)arg0);
*/
\t{
\t\tGTK_LOAD_FUNCTION(fp, gtk_native_dialog_run)
\t\tif (fp) {
\t\t\trc = (jint)((jint (CALLING_CONVENTION*)(jlong))fp)(arg0);
\t\t}
\t}'''
    if s.count(old) != 1:
        raise SystemExit('os.c: gtk_native_dialog_run call not found exactly once')
    s = s.replace(old, new)

    old = '\tgtk_popover_popdown((GtkPopover *)arg0);'
    new = '''/*
\tgtk_popover_popdown((GtkPopover *)arg0);
*/
\t{
\t\tGTK_LOAD_FUNCTION(fp, gtk_popover_popdown)
\t\tif (fp) {
\t\t\t((void (CALLING_CONVENTION*)(jlong))fp)(arg0);
\t\t}
\t}'''
    if s.count(old) != 1:
        raise SystemExit('os.c: gtk_popover_popdown call not found exactly once')
    s = s.replace(old, new)

    p.write_text(s, encoding='utf-8', newline='\n')
    print('patched os.c')


patch_java('org/eclipse/swt/widgets/FileDialog.java', FILEDIALOG_OPEN_CHOOSER)
patch_java('org/eclipse/swt/widgets/DirectoryDialog.java', DIRECTORYDIALOG_OPEN_CHOOSER)
patch_gtk_java()
patch_os_c()
print('SWT 4.17 GTK 3.18 patches applied')
