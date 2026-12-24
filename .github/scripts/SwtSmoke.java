import org.eclipse.swt.SWT;
import org.eclipse.swt.widgets.Display;
import org.eclipse.swt.widgets.DirectoryDialog;
import org.eclipse.swt.widgets.FileDialog;
import org.eclipse.swt.widgets.Menu;
import org.eclipse.swt.widgets.MenuItem;
import org.eclipse.swt.widgets.Shell;

/**
 * Minimal SWT smoke test for GTK 3.18 (Ubuntu 16.04):
 * shows a popup menu, then opens the classic DirectoryDialog and FileDialog.
 * The dialogs are cancelled externally (xdotool Escape) by the CI script.
 */
public class SwtSmoke {
	public static void main(String[] args) {
		final Display display = new Display();
		final Shell shell = new Shell(display);
		shell.setText("SWT_SMOKE_MAIN");
		shell.setSize(420, 300);
		shell.open();
		System.out.println("SWT_SMOKE_MAIN_OPEN");
		System.out.flush();

		final Menu menu = new Menu(shell, SWT.POP_UP);
		MenuItem item = new MenuItem(menu, SWT.PUSH);
		item.setText("smoke-item");

		display.timerExec(800, new Runnable() {
			public void run() {
				menu.setLocation(60, 60);
				menu.setVisible(true);
				System.out.println("SWT_SMOKE_MENU_SHOWN");
				System.out.flush();
			}
		});
		display.timerExec(2500, new Runnable() {
			public void run() {
				menu.setVisible(false);
				System.out.println("SWT_SMOKE_MENU_HIDDEN");
				System.out.flush();
				DirectoryDialog dir = new DirectoryDialog(shell);
				dir.setText("SMOKE_DIR_DIALOG");
				dir.setMessage("smoke directory dialog");
				dir.setFilterPath("/tmp");
				String dirRes = dir.open();
				System.out.println("SWT_SMOKE_DIR_DIALOG_RETURNED:" + dirRes);
				System.out.flush();
				FileDialog file = new FileDialog(shell, SWT.OPEN);
				file.setText("SMOKE_FILE_DIALOG");
				file.setFilterPath("/tmp");
				String fileRes = file.open();
				System.out.println("SWT_SMOKE_FILE_DIALOG_RETURNED:" + fileRes);
				System.out.flush();
				System.out.println("SWT_SMOKE_DONE");
				System.out.flush();
				display.timerExec(500, new Runnable() {
					public void run() {
						display.dispose();
					}
				});
			}
		});

		while (!display.isDisposed()) {
			if (!display.readAndDispatch()) {
				display.sleep();
			}
		}
		System.out.println("SWT_SMOKE_OK");
		System.out.flush();
	}
}
