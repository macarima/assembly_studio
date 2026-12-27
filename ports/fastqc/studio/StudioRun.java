import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;

import uk.ac.babraham.FastQC.Analysis.OfflineRunner;
import uk.ac.babraham.FastQC.FastQCConfig;

/**
 * Starts FastQC with settings from the environment variable FASTQC_ARGS, the path of a UTF-8 text file: lines
 * "-Dname=value" become system properties, every other line is the path of a sequence file. The command line of
 * java.exe cannot carry names in every language on Windows.
 */
public class StudioRun {
	public static void main (String [] args) throws Exception {
		java.util.List<String> files = new java.util.ArrayList<String>();
		for (String line : Files.readAllLines(Paths.get(System.getenv("FASTQC_ARGS")), StandardCharsets.UTF_8)) {
			if (line.startsWith("-D")) {
				int at = line.indexOf('=');
				System.setProperty(line.substring(2, at), line.substring(at + 1));
			}
			else if (!line.isEmpty()) {
				files.add(line);
			}
		}
		javax.imageio.ImageIO.setUseCache(false);  // no temporary files for the icons of the report
		FastQCConfig.getInstance().do_unzip = false;  // as FastQCApplication does
		new OfflineRunner(files.toArray(new String[0]));
	}
}
