"""Shared UI contracts; no claims of visual browser or assistive-device compliance."""
import unittest
from unittest.mock import patch
from ui.theme import help_text,field_help,STYLE,TOKENS


def luminance(hex_color):
    rgb=[int(hex_color[index:index+2],16)/255 for index in (1,3,5)]
    linear=[value/12.92 if value<=.04045 else ((value+.055)/1.055)**2.4 for value in rgb]
    return sum(value*weight for value,weight in zip(linear,[.2126,.7152,.0722]))


class SharedPresentation(unittest.TestCase):
    def test_help_copy_specific_and_bilingual(self):
        for label,phrase in [('Cultivated acres','Land planted'),('Actual harvest kg','actually harvested'),
            ('Independent import financing PKR','full landed'),('Protected reserve tonnes','domestic needs'),
            ('Hypothetical contribution rate','positive export profit')]:
            text=help_text(label);self.assertIn(phrase,text);self.assertIn('\n\n',text)
            self.assertLessEqual(len(text.split('\n\n')[0].split()),22)

    def test_help_markup_preserves_keys_and_escapes(self):
        with patch('ui.theme.st.markdown') as render:
            field_help('<script>Crop</script>','Meaning <unsafe>')
        html=render.call_args.args[0]
        self.assertIn('aria-describedby',html);self.assertIn('role="tooltip"',html)
        self.assertIn('name="zarai-context-help"',html);self.assertNotIn('<script>',html)
        self.assertNotIn('onclick',html)
        self.assertIn('trade event',help_text('Actual transition tonnes'))
        self.assertNotIn('harvested',help_text('Actual transition tonnes'))

    def test_palette_contrast_and_local_assets(self):
        for foreground,background in [(TOKENS['text'],TOKENS['background']),('#FFFFFF',TOKENS['primary']),('#FFFFFF','#26352F')]:
            a,b=sorted((luminance(foreground),luminance(background)),reverse=True)
            self.assertGreaterEqual((a+.05)/(b+.05),4.5)
        self.assertNotIn('https://',STYLE);self.assertNotIn('javascript',STYLE)
        self.assertIn('prefers-reduced-motion',STYLE)


if __name__=='__main__':unittest.main()
