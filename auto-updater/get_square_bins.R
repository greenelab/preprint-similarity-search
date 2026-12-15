args <- commandArgs(trailingOnly = TRUE)
data_df <- read.delim(args[1])

library(ggplot2)

bin_width = 0.85
g <- (
    ggplot(data_df, aes(x=dim1, y=dim2))
    + geom_bin2d(binwidth=bin_width)
    + theme(legend.position="left")
)
square_plot_df <- ggplot_build(g)$data[[1]]

bounds <- c("x", "y", "xmin", "xmax", "ymin", "ymax")
write.table(square_plot_df[bounds], file = args[2], sep = "\t", row.names = FALSE, quote = FALSE)
